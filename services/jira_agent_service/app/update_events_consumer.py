import json
from opentelemetry.propagate import extract

class UpdateEventsConsumer:
    def __init__(self, channel, tracer):
        self.channel = channel
        self.tracer = tracer
        self.queue_name = "jira_events"

    async def start(self):
        queue = await self.channel.declare_queue(self.queue_name, durable=True)

        print(f"Listening on {self.queue_name}")

        async with queue.iterator() as queue_iter:
            async for message in queue_iter:
                async with message.process():
                    await self.handle_message(message)

    async def handle_message(self, message):
        print("Update event received")

        body = json.loads(message.body.decode())
        context = extract(message.headers)

        with self.tracer.start_as_current_span(
            "jira_update_event",
            context=context
        ) as span:
            span.set_attribute("task_id", body.get("task_id"))

            print(f"Notifying user {body.get('reporter')} {body.get('task_id')}")