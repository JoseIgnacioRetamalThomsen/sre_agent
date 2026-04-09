from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Literal

class JiraTicketEvent(BaseModel):
    task_id: str
    event_type: Literal["jira.create", "jira.updated"] = "jira.create"

    project_key: str
    summary: str
    description: Optional[str] = None

    issue_type: str = "Bug"

    assignee: Optional[str] = None

    story_points: Optional[float] = Field(
        None, ge=0, description="Estimated effort in story points"
    )

    reporter: str = Field(
        ...,
        description="Email of the user who reporter the issue"
    )

    metadata: Optional[Dict[str, str]] = Field(default_factory=dict)