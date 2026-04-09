import subprocess
import re
import requests
from requests.auth import HTTPBasicAuth
import time
from common.config import settings


JIRA_BASE_URL = "https://xagenthackaton.atlassian.net"
EMAIL = "ppowebs@gmail.com"
API_TOKEN = "MOCK_KEY"

def start_tunnel():
    time.sleep(5)

    process = subprocess.Popen(
        ["cloudflared", "tunnel", "--url", "http://127.0.0.1:8000"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True
    )

    public_url = None

    for line in process.stdout:
        print(line.strip())

        match = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", line)
        if match:
            public_url = match.group(0)
            break

    return public_url, process

def create_webhook(url):
    api_url = f"{JIRA_BASE_URL}/rest/webhooks/1.0/webhook"

    payload = {
        "name": "FastAPI Webhook",
        "url": url + "/jira/webhook",
        "events": [
            "jira:issue_created",
            "jira:issue_updated"
        ]
    }
    print("API_RO", API_TOKEN)
    response = requests.post(
        api_url,
        json=payload,
        auth=HTTPBasicAuth(EMAIL, API_TOKEN),
        headers={"Content-Type": "application/json"}
    )

    print(response.status_code)
    print(response.text)


if __name__ == "__main__":
    print("tunnel.py started")
    tunnel_url, proc = start_tunnel()
    print("Tunnel URL:", tunnel_url)

    if tunnel_url:
        create_webhook(tunnel_url)

    proc.wait()