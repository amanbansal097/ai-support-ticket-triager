
from pydantic import BaseModel, ConfigDict


class classify_ticket(BaseModel):
    # Classify the current support ticket by category, urgency, sensitivity and assigned support team."""
    model_config = ConfigDict(extra="forbid")


class create_jira_issue(BaseModel):
    # Request Jira issue creation for the current urgent and non-sensitive support ticket.
    model_config = ConfigDict(extra="forbid")


class post_to_slack(BaseModel):
    # Request a Slack notification for the current support ticket for human review.
    model_config = ConfigDict(extra="forbid")


AGENT_TOOLS = [
    classify_ticket,
    create_jira_issue,
    post_to_slack
]
