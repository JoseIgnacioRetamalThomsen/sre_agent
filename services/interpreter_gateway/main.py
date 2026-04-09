from fastapi import FastAPI, BackgroundTasks, Request, Response
from pydantic import BaseModel
import uuid
import os
import aio_pika
import json
import httpx
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import ResourceAttributes, Resource

# OTel Setup
resource = Resource(attributes={
    ResourceAttributes.SERVICE_NAME: "interpreter-gateway"
})
provider = TracerProvider(resource=resource)
processor = BatchSpanProcessor(OTLPSpanExporter(endpoint="http://otel-collector:4318/v1/traces"))
provider.add_span_processor(processor)
trace.set_tracer_provider(provider)
tracer = trace.get_tracer(__name__)

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="SRE Agent Interpreter Gateway")
FastAPIInstrumentor.instrument_app(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class IntentRequest(BaseModel):
    intent: str
    metadata: dict = {}

class IntentResponse(BaseModel):
    task_id: str
    status: str

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")

from opentelemetry import context
from opentelemetry.propagate import inject, extract

import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def publish_task(task_id: str, intent: str, otel_context=None):
    routing_key = "tasks.interpreter"
    # Use the passed context for the new span
    with tracer.start_as_current_span("publish_to_rabbitmq", context=otel_context) as span:
        # Manual Enrichment (SRE Spec US3)
        span.set_attribute("messaging.rabbitmq.routing_key", routing_key)
        span.set_attribute("task_id", task_id)
        
        connection = await aio_pika.connect_robust(RABBITMQ_URL)
        async with connection:
            channel = await connection.channel()
            
            # Standard OTel Header Injection (uses current context which is the span above)
            headers = {}
            inject(headers)
            
            message_body = json.dumps({
                "task_id": task_id,
                "intent": intent
            })
            
            await channel.default_exchange.publish(
                aio_pika.Message(
                    body=message_body.encode(),
                    headers=headers
                ),
                routing_key=routing_key
            )

class IncidentReportRequest(BaseModel):
    incident_details: str = ""
    product: dict = None
    metadata: dict = {}

class ImageUploadResponse(BaseModel):
    url: str

@app.post("/upload-image", response_model=ImageUploadResponse)
async def upload_image(request: Request):
    # In a real scenario, we'd process the multipart/form-data.
    # For now, we return a mock absolute URL as per spec.
    return ImageUploadResponse(url="http://localhost:5173/assets/product-preview-placeholder.png")

@app.post("/intent", response_model=IntentResponse, status_code=202)
async def submit_intent(request_body: IntentRequest, request: Request, background_tasks: BackgroundTasks):
    task_id = str(uuid.uuid4())
    otel_ctx = extract(request.headers)
    background_tasks.add_task(publish_task, task_id, request_body.intent, otel_ctx)
    return IntentResponse(task_id=task_id, status="accepted")

# OTLP Proxy Implementation
COLLECTOR_URL = os.getenv("OTEL_COLLECTOR_URL", "http://otel-collector:4318")

import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def forward_telemetry(payload: dict, path: str, request: Request):
    user_agent = request.headers.get("user-agent", "unknown")
    client_ip = request.client.host if request.client else "unknown"
    
    context = extract(request.headers)
    with tracer.start_as_current_span(f"proxy_{path}", context=context) as span:
        span.set_attribute("http.user_agent", user_agent)
        span.set_attribute("http.client_ip", client_ip)
        
        logger.info(f"DEBUG: Proxying {path} from {client_ip}")
        
        # Enrichment: add attributes to all resource instances
        key_root = "resourceLogs" if "logs" in path else "resourceSpans"
        if key_root in payload:
            for resource_entry in payload[key_root]:
                if "resource" not in resource_entry:
                    resource_entry["resource"] = {}
                attributes = resource_entry["resource"].get("attributes", [])
                attributes.append({"key": "browser.user_agent", "value": {"stringValue": user_agent}})
                attributes.append({"key": "client.ip", "value": {"stringValue": client_ip}})
                resource_entry["resource"]["attributes"] = attributes
                
        async with httpx.AsyncClient() as client:
            try:
                resp = await client.post(f"{COLLECTOR_URL}{path}", json=payload)
                logger.info(f"DEBUG: Collector response for {path}: {resp.status_code}")
                return Response(content=resp.content, status_code=resp.status_code)
            except Exception as e:
                logger.error(f"DEBUG: Collector error for {path}: {str(e)}")
                return Response(content=str(e), status_code=500)

@app.post("/report-incident", response_model=IntentResponse, status_code=202)
async def report_incident(request_body: IncidentReportRequest, request: Request, background_tasks: BackgroundTasks):
    task_id = str(uuid.uuid4())
    otel_ctx = extract(request.headers)
    
    # Debug: Log the extracted trace context
    from opentelemetry import trace as trace_api
    span_ctx = trace_api.get_current_span(otel_ctx).get_span_context()
    if span_ctx.is_valid:
        logger.info(f"DEBUG: Extracted Trace ID {format(span_ctx.trace_id, '032x')} from headers")
    else:
        logger.info("DEBUG: No valid trace context extracted from headers")

    # If it's a product submission, we extract the description for the intent
    if request_body.product and "object" in request_body.product:
        intent = request_body.product["object"].get("description", "Product Submission")
        background_tasks.add_task(publish_task, task_id, intent, otel_ctx)
    else:
        background_tasks.add_task(publish_task, task_id, request_body.incident_details, otel_ctx)
        
    return IntentResponse(task_id=task_id, status="accepted")

@app.options("/v1/traces")
@app.options("/v1/logs")
async def proxy_options(request: Request):
    return Response(status_code=200, headers={
        "Access-Control-Allow-Origin": "http://localhost:5173",
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Access-Control-Allow-Headers": "*",
        "Access-Control-Allow-Credentials": "true",
    })

@app.post("/v1/logs")
async def proxy_logs(request: Request):
    payload = await request.json()
    return await forward_telemetry(payload, "/v1/logs", request)

@app.post("/v1/traces")
async def proxy_traces(request: Request):
    payload = await request.json()
    return await forward_telemetry(payload, "/v1/traces", request)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
