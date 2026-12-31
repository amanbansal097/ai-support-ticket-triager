
from uuid import uuid4
from typing import Literal

from langchain_core.tools import tool


@tool
def create_jira_issue(
    ticket_id: str,
    category: Literal[
        "billing",
        "technical",
        "account",
        "other"
    ],
    urgent: bool,
    sensitive: bool,
    classified: bool,
    jira_created: bool
) -> dict:
    """Create a mock Jira issue for an urgent,
    classified and non-sensitive support ticket."""

    if not classified:
        return {
            "success": False,
            "reason": "Ticket must be classified first."
        }

    if sensitive:
        return {
            "success": False,
            "reason": "Sensitive tickets cannot be escalated automatically."
        }

    if not urgent:
        return {
            "success": False,
            "reason": "Only urgent tickets require Jira escalation."
        }

    if jira_created:
        return {
            "success": False,
            "reason": "Jira issue already exists."
        }

    issue_id = f"SUP-{uuid4().hex[:8].upper()}"

    return {
        "success": True,
        "jira_created": True,
        "jira_issue_id": issue_id,
        "ticket_id": ticket_id,
        "category": category,
        "priority": "High",
        "provider": "mock"
    }
