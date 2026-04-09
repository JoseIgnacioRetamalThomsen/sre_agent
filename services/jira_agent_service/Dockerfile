FROM python:3.9-slim

WORKDIR /app

COPY jira_agent_service/app/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY jira_agent_service/app/ ./
COPY common/ ./common/
copy schemas/ ./schemas

CMD ["python", "-u", "main.py"]