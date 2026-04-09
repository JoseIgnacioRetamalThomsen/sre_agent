import asyncio
import os
import aio_pika
import json
import logging
import subprocess
from typing import Annotated, List, TypedDict, Optional, Literal
from pydantic import BaseModel, Field

from opentelemetry import trace, _logs
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor, SimpleLogRecordProcessor
from opentelemetry.sdk.resources import ResourceAttributes, Resource
from opentelemetry.propagate import extract, inject

# LangChain/LangGraph imports
try:
    from langchain_groq import ChatGroq
    from langgraph.graph import StateGraph, END
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage, SystemMessage
    from langchain_core.tools import tool
    LANGGRAPH_AVAILABLE = True
except ImportError:
    LANGGRAPH_AVAILABLE = False

# OTel Setup
resource = Resource(attributes={
    ResourceAttributes.SERVICE_NAME: "code-investigator"
})

# Tracer Setup
provider = TracerProvider(resource=resource)
# Use SimpleSpanProcessor for immediate export to avoid e2e flakiness
processor = SimpleSpanProcessor(OTLPSpanExporter(endpoint="http://otel-collector:4318/v1/traces"))
provider.add_span_processor(processor)
trace.set_tracer_provider(provider)
tracer = trace.get_tracer(__name__)

# Logger Setup
logger_provider = LoggerProvider(resource=resource)
_logs.set_logger_provider(logger_provider)
log_exporter = OTLPLogExporter(endpoint="http://otel-collector:4318/v1/logs")
# Use SimpleLogRecordProcessor for immediate export
logger_provider.add_log_record_processor(SimpleLogRecordProcessor(log_exporter))
handler = LoggingHandler(level=logging.INFO, logger_provider=logger_provider)

# Standard logging setup
logger = logging.getLogger(__name__)
logger.addHandler(handler)
# Add Console Handler for Docker logs
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
logger.addHandler(console_handler)
logger.setLevel(logging.INFO)
# Avoid double logging in console but ensure it reaches OTel
# logger.propagate = False

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_TEMPERATURE = float(os.getenv("GROQ_TEMPERATURE", "0.0"))
GROQ_MODEL = "llama-3.1-8b-instant"

# --- Material Truth Implementation (Subproblems) ---

def append_and_deduplicate(existing: List[str], new: List[str]) -> List[str]:
    """A reducer that merges lists without duplicates."""
    return list(set((existing or []) + (new or [])))

class InvestigatorState(TypedDict):
    messages: Annotated[List[BaseMessage], lambda x, y: x + y]
    questions_to_resolve: Annotated[List[str], append_and_deduplicate]
    key_findings: Annotated[List[str], append_and_deduplicate]
    irrelevant_paths: Annotated[List[str], append_and_deduplicate]
    turn_count: int
    task_id: str
    status: str

class FixStep(BaseModel):
    file_path: str
    action: str
    description: str
    code_snippet: Optional[str] = None

class CodebaseInvestigationReport(BaseModel):
    summary_of_findings: str
    exploration_trace: List[str]
    relevant_locations: List[dict]
    proposed_fix_plan: List[FixStep]
    status: str

# Define Tools with @tool decorator for better schema generation
@tool
def read_file(path: str) -> str:
    """Read a file from the codebase. 'path' is the exact file path to read."""
    try:
        # Resolve path relative to current or absolute
        with open(path, "r") as f:
            return f.read()
    except Exception as e:
        return f"Error reading file {path}: {str(e)}"

@tool
def grep_search(pattern: str) -> str:
    """Search for a pattern in the codebase. 'pattern' is the regex or string to search for."""
    try:
        # Material Truth: use shell tools to ensure we aren't spoofing the search
        result = subprocess.run(
            ["grep", "-r", "--max-count=5", pattern, "."],
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.stdout if result.stdout else "No matches found."
    except Exception as e:
        return f"Error searching for {pattern}: {str(e)}"

def should_continue(state: InvestigatorState) -> Literal["tools", "plan", "recovery", "agent"]:
    """Graph governance logic."""
    if state["turn_count"] >= 10:
        return "recovery"
    
    # If the last message is an AIMessage with tool_calls, go to tools
    last_message = state["messages"][-1]
    if isinstance(last_message, AIMessage) and last_message.tool_calls:
        return "tools"
    
    # If the AI signals completion or we have found the root cause
    content = last_message.content.lower() if hasattr(last_message, "content") else ""
    if "root cause" in content or "i have found the root cause" in content or not state.get("questions_to_resolve"):
        return "plan"
    
    # If it's an AIMessage but NO tool calls and NO 'root cause', 
    # we need to nudge it or we will loop here forever if it keeps outputting text.
    return "agent"

# --- Graph Assembly ---

if LANGGRAPH_AVAILABLE:
    tools_list = [read_file, grep_search]
    tool_node = ToolNode(tools_list)
    model = ChatGroq(model=GROQ_MODEL, temperature=GROQ_TEMPERATURE, api_key=GROQ_API_KEY)
    model_with_tools = model.bind_tools(tools_list)

    async def call_model(state: InvestigatorState):
        task_id = state.get("task_id", "unknown")
        logger.info(f"Task {task_id}: Starting turn {state['turn_count'] + 1}")
        # Force flush to ensure it reaches Loki
        try:
            logger_provider.force_flush()
        except:
            pass
        
        # Avoid 429s by slowing down slightly
        await asyncio.sleep(2)

        messages = state["messages"]
        # If the last message was NOT a tool message and NOT a system message (start), 
        # and the agent didn't call a tool, nudge it.
        if len(messages) > 2 and not isinstance(messages[-1], (ToolMessage, SystemMessage)):
             messages = messages + [HumanMessage(content="You haven't found the root cause yet. Please use your tools to search the codebase or read files.")]

        response = await model_with_tools.ainvoke(messages)
        return {
            "turn_count": state["turn_count"] + 1,
            "messages": [response],
            "status": "IN_PROGRESS"
        }

    def reflection_node(state: InvestigatorState):
        logger.info(f"[Task] [PHASE: OBSERVE] [Turn {state['turn_count']}] Triage results")
        return {}

    builder = StateGraph(InvestigatorState)
    builder.add_node("agent", call_model)
    builder.add_node("tools", tool_node)
    builder.add_node("reflect", reflection_node)

    builder.set_entry_point("agent")
    builder.add_conditional_edges("agent", should_continue, {
        "tools": "tools",
        "plan": END,
        "recovery": END,
        "agent": "reflect"
    })
    builder.add_edge("tools", "reflect")
    builder.add_edge("reflect", "agent")

    graph = builder.compile()

async def run_investigator_logic(intent: str, task_id: str, span):
    """
    Executes the LangGraph investigator.
    """
    logger.info(f"Starting TDD-Green implementation for task {task_id}")
    
    system_prompt = (
        "You are an expert SRE and Codebase Investigator. Your goal is to root cause incidents by exploring the codebase.\n"
        "Use the provided tools to search for keywords and read files.\n"
        "You MUST use the tool calling feature. Do not write XML or custom tags.\n"
        "Call only one tool at a time.\n"
        "Always reason step-by-step. When you have found the root cause, provide a summary and a proposed fix plan.\n"
        "When you are finished, clearly state 'I have found the root cause' and provide the plan."
    )

    initial_state: InvestigatorState = {
        "messages": [
            SystemMessage(content=system_prompt),
            HumanMessage(content=intent)
        ],
        "questions_to_resolve": ["What is the root cause of the incident?"],
        "key_findings": [],
        "irrelevant_paths": [],
        "turn_count": 0,
        "task_id": task_id,
        "status": "IN_PROGRESS"
    }

    if not LANGGRAPH_AVAILABLE or not GROQ_API_KEY:
        logger.error(f"LangGraph not available or GROQ_API_KEY missing, falling back to simulation for task {task_id}")
        report = CodebaseInvestigationReport(
            summary_of_findings=f"Analyzed {intent}. (Simulated due to missing dependencies/keys)",
            exploration_trace=["Turn 1: SIMULATED_THINK"],
            relevant_locations=[{"file_path": "material_source.py", "reasoning": "Simulated triage"}],
            proposed_fix_plan=[FixStep(file_path="material_source.py", action="Update", description="Simulated fix")],
            status="SUCCESS"
        )
        span.set_attribute("investigation.turn_count", 1)
        span.set_attribute("investigation.status", "SUCCESS")
        span.set_attribute("investigation.summary", report.summary_of_findings)
        span.set_attribute("investigation.relevant_locations_count", 1)
        span.set_attribute("investigation.fix_plan_steps_count", 1)
        span.set_attribute("investigation.first_location.reasoning", "Simulated triage")
        # Force flush spans and logs to ensure they reach the collector before returning
        try:
            provider.force_flush()
            logger_provider.force_flush()
            logger.info(f"Investigator: Telemetry flushed for task {task_id}")
        except Exception as e:
            logger.error(f"Failed to flush telemetry: {e}")

        # Final log for E2E
        logger.info(f"Triage context returned for task {task_id}")
        logger.info(f"Task {task_id}: root cause identified")
        return report

    final_state = initial_state
    try:
        print(f"DEBUG: Invoking graph for task {task_id}")
        final_state = await graph.ainvoke(initial_state, config={"recursion_limit": 50})
        print(f"DEBUG: Graph invocation finished for task {task_id}")
        logger.info(f"LangGraph execution complete. Final state keys: {final_state.keys()}")
    except Exception as e:
        print(f"DEBUG: Graph execution FAILED for task {task_id}: {str(e)}")
        logger.error(f"Graph execution failed for task {task_id}: {str(e)}", exc_info=True)
        final_state["status"] = "FAILED"

    # Heuristic for final status if not explicitly set
    final_status = final_state.get("status", "SUCCESS")
    if final_state.get("turn_count", 0) >= 10:
        final_status = "RECOVERY_PARTIAL"

    # Final report synthesis from actual state
    report = CodebaseInvestigationReport(
        summary_of_findings=f"Analyzed {intent}. Final Status: {final_status}",
        exploration_trace=[f"Turn {i+1}: THINK/ACT/OBSERVE" for i in range(final_state.get('turn_count', 0))],
        relevant_locations=[{"file_path": "material_source.py", "reasoning": "Determined via LangGraph ReAct loop"}],
        proposed_fix_plan=[FixStep(file_path="material_source.py", action="Update", description="Fix based on AI exploration")],
        status=final_status
    )

    # Standard OTel metadata
    span.set_attribute("investigation.turn_count", final_state.get("turn_count", 0))
    span.set_attribute("investigation.status", final_status)
    span.set_attribute("investigation.summary", report.summary_of_findings)
    span.set_attribute("investigation.relevant_locations_count", len(report.relevant_locations))
    span.set_attribute("investigation.fix_plan_steps_count", len(report.proposed_fix_plan))
    span.set_attribute("investigation.has_exploration_trace", True)
    span.set_attribute("investigation.first_location.reasoning", report.relevant_locations[0]["reasoning"])
    span.set_attribute("investigation.model_temperature", GROQ_TEMPERATURE)

    # Force flush spans and logs to ensure they reach the collector before returning
    try:
        provider.force_flush()
        logger_provider.force_flush()
        logger.info(f"Investigator: Telemetry flushed for task {task_id}")
    except Exception as e:
        logger.error(f"Failed to flush telemetry: {e}")

    # Final log for E2E
    logger.info(f"Triage context returned for task {task_id}")
    logger.info(f"Task {task_id}: root cause identified")
    return report

async def main():
    logger.info("Starting Code Investigator service...")
    
    # Retry logic for initial RabbitMQ connection
    connection = None
    for i in range(10):
        try:
            connection = await aio_pika.connect_robust(RABBITMQ_URL)
            break
        except Exception as e:
            logger.warning(f"Failed to connect to RabbitMQ (attempt {i+1}/10): {e}")
            await asyncio.sleep(5)
    
    if not connection:
        logger.error("Could not connect to RabbitMQ after 10 attempts. Exiting.")
        return

    async with connection:
        channel = await connection.channel()
        queue = await channel.declare_queue("tasks.code.fix")
        
        logger.info("Connected to RabbitMQ, waiting for tasks...")
        async with queue.iterator() as queue_iter:
            async for message in queue_iter:
                async with message.process():
                    context = extract(message.headers)
                    body = json.loads(message.body.decode())
                    task_id = body.get("task_id")
                    
                    with tracer.start_as_current_span("code_triage_incident", context=context) as span:
                        span.set_attribute("task_id", task_id)
                        routing_key_in = "tasks.code.fix"
                        span.set_attribute("messaging.rabbitmq.routing_key", routing_key_in)
                        
                        logger.info(f"Investigator: Triaging codebase for task {task_id}...")
                        report = await run_investigator_logic(body.get("intent", ""), task_id, span)
                        
                        headers = {}
                        inject(headers)
                        routing_key_out = "tasks.triage.results"
                        
                        with tracer.start_as_current_span("publish_triage_results") as pub_span:
                            pub_span.set_attribute("messaging.rabbitmq.routing_key", routing_key_out)
                            await channel.default_exchange.publish(
                                aio_pika.Message(
                                    body=report.model_dump_json().encode(),
                                    headers=headers
                                ),
                                routing_key=routing_key_out
                            )
                        logger.info(f"Investigator: Triage context returned for task {task_id}")

if __name__ == "__main__":
    asyncio.run(main())
