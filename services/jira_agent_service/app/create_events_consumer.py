import json
from opentelemetry.propagate import extract

from jira_client import JiraClient
from schemas.jira_ticket import JiraTicketEvent


class CreateEventsConsumer:
    def __init__(self, channel, tracer):
        self.channel = channel
        self.tracer = tracer
        self.queue_name = "tasks.interpreter"
        self.jira_client = JiraClient()

    async def start(self):
        queue = await self.channel.declare_queue(self.queue_name, durable=True)

        print(f"Listening on {self.queue_name}")

        async with queue.iterator() as queue_iter:
            async for message in queue_iter:
                async with message.process():
                    await self.handle_message(message)

    async def handle_message(self, message):
        print("Create event received")

        body = json.loads(message.body.decode())
        context = extract(message.headers)



        with self.tracer.start_as_current_span(
            "jira_create_event",
            context=context
        ) as span:
            span.set_attribute("task_id", body.get("task_id"))

            print(f"Creating Jira ticket for task {body.get('task_id')}")
            event = JiraTicketEvent(**body)
            print("Validated event:", event)
            if event.event_type == "jira.create":
                self.jira_client.create_issue_from_event(event)