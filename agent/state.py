
from typing import Literal, Annotated
from operator import add

from langgraph.graph import MessagesState


class AgentState(MessagesState, total=False):

    # Ticket details
    ticket_id: str
    raw_text: str

    # Classification
    classified: bool

    category: Literal[
        "billing",
        "technical",
        "account",
        "other"
    ]

    urgent: bool
    sensitive: bool
    team: str

    # Jira
    jira_created: bool
    jira_issue_id: str

    # Slack
    slack_posted: bool

    # Execution tracking
    tool_call_count: int

    tool_call_log: Annotated[
        list[dict],
        add
    ]

    # Execution status
    final_status: Literal[
        "running",
        "completed",
        "failed",
        "limit_reached"
    ]

    error: str
