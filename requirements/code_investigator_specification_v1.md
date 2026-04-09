# Codebase Investigator: Technical Specification (v1.0)

This document specifies the transition of the `code-investigator` service from a simulation to a production-ready, LangGraph-based architecture.

## 1. Core Architecture: The ReAct Loop
The investigator follows a structured **Think-Act-Observe** pattern implemented as a stateful graph.

### 1.1 State Management (InvestigatorState)
The state is managed using a `TypedDict` with `Annotated` types and custom **Reducers** to ensure cumulative memory across turns.

| Key | Type | Reducer Logic | Purpose |
| :--- | :--- | :--- | :--- |
| `messages` | `list` | `add_messages` | Standard conversation history for the LLM. |
| `questions_to_resolve` | `list` | `merge_findings` | The "To-Do" list. Mission concludes when empty. |
| `key_findings` | `list` | `merge_findings` | Confirmed architectural facts and code snippets. |
| `irrelevant_paths` | `list` | `append_unique` | Blacklist of files/folders to save turn budget. |
| `turn_count` | `int` | `increment` | Tracks the 10-turn limit. |
| `status` | `enum` | `overwrite` | `SUCCESS`, `RECOVERY_PARTIAL`, or `FAILED`. |

### 1.2 Graph Nodes
1.  **Agent Node (THINK):** Uses `ChatGroq` with the **llama-3.1-8b-instant** model. Processes the current state and decides on the next tool call.
2.  **Tool Node (ACT):** Executes read-only analysis tools (`ls`, `read_file`, `glob`, `grep_search`).
3.  **Reflection Node (OBSERVE):** A specialized processing node that triages tool output. It updates the Research Journal (findings/questions) and identifies "Noise" (irrelevant paths).
4.  **Planning Node:** Triggered after research is complete. Grants **1 discrete extension turn** to synthesize the `FixPlan`.
5.  **Recovery Node:** Triggered at Turn 10 if research is incomplete. Filters for `is_verified` findings and prepends a "Final Warning" disclaimer.

## 2. Technical Constraints
- **Turn Limit:** Hard cap at **10 research turns**.
- **Execution Mode:** Non-interactive; ambiguities must be resolved via code exploration.
- **Read-Only:** Strictly limited to analytical tools; no write access to the codebase.
- **Model Provider:** **Groq** (specifically optimized for high-speed llama-3.1-8b-instant inference).

## 3. Reporting Schema
The final report is published to RabbitMQ (`tasks.triage.results`) using the following Pydantic structure:

- **SummaryOfFindings:** High-level architectural root cause.
- **ExplorationTrace:** Chronological log of tools and reasoning.
- **RelevantLocations:** List of verified symbols and files (including reasoning).
- **ProposedFixPlan:** A step-by-step technical design for resolving the issue.
- **Status:** One of `SUCCESS`, `RECOVERY_PARTIAL`, or `FAILED`.

## 4. Implementation Phases

### Phase 1: Foundation
- Define the `InvestigatorState` and Reducers.
- Implement Pydantic models for the Research Journal and Final Report.
- Update `requirements.txt` (`langgraph`, `langchain-groq`, `pydantic`).

### Phase 2: Node Logic & Tools
- Implement the `Reflection Node` with "Signal-to-Noise" triage logic.
- Implement the read-only Tool Suite.
- Configure `ChatGroq` with the Qwen model and custom system prompts.

### Phase 3: Graph Logic & Recovery
- Build the `StateGraph` with conditional edges.
- Implement the 10-turn limit and Planning extension.
- Develop the Recovery Protocol and report synthesis.

### Phase 4: Integration
- Replace the simulation in `services/code_investigator/main.py` with `graph.ainvoke()`.
- Preserve and enhance OTel instrumentation (trace propagation and custom span attributes).
- Validate RabbitMQ connectivity and payload schema.
