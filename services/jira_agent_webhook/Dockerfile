FROM python:3.9-slim

WORKDIR /app

COPY jira_agent_webhook/app/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY jira_agent_webhook/app/ ./
COPY common/ ./common/
copy schemas/ ./schemas


RUN apt-get update && apt-get install -y curl && \
    curl -L https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -o /usr/local/bin/cloudflared && \
    chmod +x /usr/local/bin/cloudflared


CMD ["bash", "-c", "uvicorn main:app --host 0.0.0.0 --port 8000 & python -u tunnel.py"]
