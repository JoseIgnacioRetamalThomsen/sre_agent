import asyncio
import os
import aio_pika
import json
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import ResourceAttributes, Resource
from opentelemetry.propagate import extract

from create_events_consumer import CreateEventsConsumer
from update_events_consumer import UpdateEventsConsumer

# OTel Setup
resource = Resource(attributes={
    ResourceAttributes.SERVICE_NAME: "jira-agent-service"
})
provider = TracerProvider(resource=resource)
processor = BatchSpanProcessor(
    OTLPSpanExporter(endpoint="http://otel-collector:4318/v1/traces")
)
provider.add_span_processor(processor)
trace.set_tracer_provider(provider)
tracer = trace.get_tracer(__name__)

RABBITMQ_URL = os.getenv(
    "RABBITMQ_URL",
    "amqp://guest:guest@rabbitmq:5672/"
)

async def connect_with_retry():
    while True:
        try:
            print(f"Connecting to {RABBITMQ_URL}...")
            connection = await aio_pika.connect_robust(RABBITMQ_URL)
            print("Connected to RabbitMQ")
            return connection
        except Exception as e:
            print("Connection failed, retrying in 5s...", e)
            await asyncio.sleep(5)

async def main():
    connection = await connect_with_retry()

    async with connection:
        channel = await connection.channel()

        update_consumer = UpdateEventsConsumer(channel, tracer)
        create_consumer = CreateEventsConsumer(channel, tracer)

        # run both consumers concurrently
        await asyncio.gather(
            update_consumer.start(),
            create_consumer.start()
        )

if __name__ == "__main__":
    print("Starting service...")
    asyncio.run(main())
