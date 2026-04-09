from typing import Dict, Any
from schemas.jira_ticket import JiraTicketEvent

def parse_jira_webhook(payload: Dict[str, Any]) -> JiraTicketEvent:
    issue = payload.get("issue", {})
    fields = issue.get("fields", {})

    reported_email = fields.get("customfield_10073")

    if not reported_email:
        raise ValueError("Missing reported email (customfield_10073)")

    return JiraTicketEvent(
        task_id=issue.get("key"),
        event_type="jira.create" if payload.get("webhookEvent") == "jira:issue_created" else "jira.updated",

        project_key=fields.get("project", {}).get("key"),
        summary=fields.get("summary"),
        description=fields.get("description"),

        issue_type=fields.get("issuetype", {}).get("name", "Bug"),

        assignee=(
            fields.get("assignee", {}).get("displayName")
            if fields.get("assignee")
            else None
        ),

        reporter=reported_email,

        metadata={
            "status": fields.get("status", {}).get("name"),
            "priority": fields.get("priority", {}).get("name"),
            "reporter_accountId": fields.get("reporter", {}).get("accountId"),
        }
    )