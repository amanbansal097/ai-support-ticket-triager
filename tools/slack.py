
from typing import Literal

from langchain_core.tools import tool


@tool
def post_to_slack(
    ticket_id: str,
    category: Literal[
        "billing",
        "technical",
        "account",
        "other"
    ],
    team: str,
    urgent: bool,
    sensitive: bool,
    classified: bool,
    slack_posted: bool
) -> dict:
    """Post a mock support ticket notification
    to Slack for human review."""

    if not classified:
        return {
            "success": False,
            "reason": "Ticket must be classified first."
        }

    if slack_posted:
        return {
            "success": False,
            "reason": "Ticket already posted to Slack."
        }

    message = {
        "ticket_id": ticket_id,
        "category": category,
        "assigned_team": team,
        "priority": "High" if urgent else "Normal",
        "sensitive": sensitive,
        "status": "Pending human review"
    }

    return {
        "success": True,
        "slack_posted": True,
        "channel": "#support-review",
        "message": message,
        "provider": "mock"
    }
