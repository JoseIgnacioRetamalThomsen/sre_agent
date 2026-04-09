import pika
import json
from schemas.jira_ticket import JiraTicketEvent

RABBIT_HOST = "rabbitmq"
QUEUE_NAME = "jira_events"

def send_to_queue(event: JiraTicketEvent, headers: dict):
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host=RABBIT_HOST, port=5672)
    )
    channel = connection.channel()
    message = event.model_dump()
    channel.queue_declare(queue=QUEUE_NAME, durable=True)

    channel.basic_publish(
        exchange="",
        routing_key=QUEUE_NAME,
        body=json.dumps(message),
        properties=pika.BasicProperties(
            delivery_mode=2,
            headers=headers
        ),
    )

    connection.close()