
from typing import Literal

from pydantic import BaseModel, Field
from langchain_core.tools import tool
from langchain_core.messages import SystemMessage, HumanMessage

from agent.llm import load_llm
from agent.prompts import CLASSIFICATION_SYSTEM_PROMPT


# Classification schema
class TicketClassification(BaseModel):

    category: Literal[
        "billing",
        "technical",
        "account",
        "other"
    ] = Field(
        description="Support ticket category"
    )

    urgent: bool = Field(
        description="Whether immediate attention is required"
    )

    sensitive: bool = Field(
        description="Whether the ticket contains or concerns sensitive information"
    )


# Support team mapping
TEAMS = {
    "billing": "Billing Support",
    "technical": "Technical Support",
    "account": "Account Support",
    "other": "General Support"
}


# Initialize LLM
llm = load_llm()

classification_llm = llm.with_structured_output(
    TicketClassification,
    method="json_schema"
)

# Classification tool
@tool
def classify_ticket(ticket: str) -> dict:
    """Classify a support ticket by category,
    urgency, sensitivity and assigned support team."""

    messages = [
        SystemMessage(content=CLASSIFICATION_SYSTEM_PROMPT),
        HumanMessage(content=ticket)
    ]

    result = classification_llm.invoke(messages)

    classification = result.model_dump()

    classification["team"] = TEAMS[
        classification["category"]
    ]

    return classification
