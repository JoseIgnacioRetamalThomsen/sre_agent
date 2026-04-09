from jira import JIRA
from schemas.jira_ticket import JiraTicketEvent
from common.config import settings

class JiraClient:
    def __init__(self):
        self.client = JIRA(
    server="https://xagenthackaton.atlassian.net/",
    basic_auth=("ppowebs@gmail.com", "MOCK_KEY"),
        )

    def create_issue_from_event(self, event: JiraTicketEvent):
        fields = {
            "project": {"key": event.project_key},
            "summary": event.summary,
            "description": event.description or "",
            "issuetype": {"name": event.issue_type},
        }

        fields["customfield_10073"] = event.reporter

        if event.assignee:
            fields["assignee"] = {"name": event.assignee}

        if event.story_points is not None:
            fields["customfield_10016"] = event.story_points  # ⚠️ adjust ID

        if event.metadata:
            # Example: attach labels from metadata
            labels = event.metadata.get("labels")
            if labels:
                fields["labels"] = labels

        issue = self.client.create_issue(fields=fields)

        print(f"Jira issue created: {issue.key}")

        return issue
