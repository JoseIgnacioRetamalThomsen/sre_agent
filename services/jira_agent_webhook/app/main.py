from opentelemetry.propagate import extract
from common.tracing import init_tracer
from common.config import settings
from fastapi import FastAPI, Request
from rabbit import send_to_queue
import json
from parser import parse_jira_webhook
from opentelemetry.propagate import inject
app = FastAPI()

tracer = init_tracer(
    service_name=settings.SERVICE_NAME,
    otel_endpoint=settings.OTEL_ENDPOINT
)


@app.post("/jira/webhook")
async def jira_webhook(request: Request):
    print("Request", flush=True)
    payload = await request.json()

    event = payload.get("webhookEvent")
    issue = payload.get("issue", {}).get("key")
    context = extract(request.headers)


    jira_ticket = parse_jira_webhook(payload)
    print("JiraTicketEvent", jira_ticket, flush=True)
    print("Header:", request.headers)
    print("FULL PAYLOAD:")
    print(json.dumps(payload, indent=2))
    print("Event:", event)
    print("Issue:", issue)
    with tracer.start_as_current_span("jira_webhook_handler", context=context) as span:
        span.set_attribute("task_id", jira_ticket.task_id)
        headers = {}
        inject(headers)
        message = {
            "trace": context,
            "event": jira_ticket.model_dump()
        }
        send_to_queue(jira_ticket, headers)
        print(f"Sent to RabbitMQ queue: {message}", flush=True)
    return {"ok": True}