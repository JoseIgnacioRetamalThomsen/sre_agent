import os
from dotenv import load_dotenv

load_dotenv()

class Settings:

    RABBITMQ_URL = os.getenv("RABBITMQ_URL")
    OTEL_ENDPOINT = os.getenv("OTEL_ENDPOINT", "http://otel-collector:4318/v1/traces")
    SERVICE_NAME = os.getenv("SERVICE_NAME")
settings = Settings()