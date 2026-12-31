import sys
from uuid import uuid4
from dotenv import load_dotenv

from langchain_core.messages import HumanMessage

from agent.state import AgentState
from agent.graph import agent_graph
from observability import trace_agent_run, log_classification, log_jira_creation, log_slack_posting, log_error

# Load environment variables
load_dotenv()


def initialize_state(ticket_text: str) -> dict:
    # Initialize the agent state with a new support ticket.
    return {
        "ticket_id": f"TKT-{uuid4().hex[:8].upper()}",
        "raw_text": ticket_text,
        "messages": [HumanMessage(content=ticket_text)],
        "classified": False,
        "category": None,
        "urgent": False,
        "sensitive": False,
        "team": None,
        "jira_created": False,
        "jira_issue_id": None,
        "slack_posted": False,
        "tool_call_count": 0,
        "tool_call_log": [],
        "final_status": "running",
        "error": None
    }


def format_tool_log(tool_log: list[dict]) -> str:
    """
    Format tool call history for display.
    
    Returns a formatted string showing each tool call and its result.
    """
    
    if not tool_log:
        return "  No tool calls recorded"
    
    lines = []
    for idx, entry in enumerate(tool_log, 1):
        tool_name = entry.get("tool", "unknown")
        status = entry.get("status", "unknown").upper()
        
        lines.append(f"  Call #{idx}: {tool_name} - {status}")
        
        if entry.get("reason"):
            lines.append(f"    Reason: {entry['reason']}")
    
    return "\n".join(lines)


def display_results(state: AgentState):
    """
    Display processing results in a clean, structured format.
    
    Shows:
    - Ticket ID
    - Classification results
    - Urgency and Sensitivity
    - Assigned team
    - Jira and Slack status
    - Tool call history
    """
    
    print("\n" + "=" * 70)
    print("SUPPORT TICKET TRIAGER - RESULTS")
    print("=" * 70)
    
    # Ticket info
    print(f"\nTicket ID:        {state.get('ticket_id')}")
    print(f"Status:           {state.get('final_status', 'unknown').upper()}")
    
    # Classification
    print(f"\nClassification:")
    print(f"  Category:       {state.get('category', 'Not classified').upper()}")
    print(f"  Urgency:        {'URGENT' if state.get('urgent') else 'Normal'}")
    print(f"  Sensitivity:    {'SENSITIVE' if state.get('sensitive') else 'Non-sensitive'}")
    print(f"  Assigned Team:  {state.get('team', 'Not assigned')}")
    
    # Escalation
    print(f"\nEscalation:")
    if state.get("jira_created"):
        print(f"  Jira:           ✓ Created (Issue: {state.get('jira_issue_id')})")
    elif state.get("classified"):
        reason = "Not urgent"
        if state.get("sensitive"):
            reason = "Sensitive ticket blocked"
        elif state.get("urgent"):
            reason = "Failed to create"
        print(f"  Jira:           ✗ {reason}")
    else:
        print(f"  Jira:           ✗ Not attempted (not classified)")
    
    if state.get("slack_posted"):
        print(f"  Slack:          ✓ Posted to #support-review")
    else:
        print(f"  Slack:          ✗ Not posted")
    
    # Tool calls
    print(f"\nTool Call History:")
    print(format_tool_log(state.get("tool_call_log", [])))
    
    # Execution stats
    print(f"\nExecution Statistics:")
    print(f"  Total Tool Calls: {state.get('tool_call_count', 0)}")
    
    if state.get("error"):
        print(f"\nError: {state.get('error')}")
    
    print("\n" + "=" * 70)


@trace_agent_run
def run_agent(ticket_text: str):
    print(f"\nProcessing ticket...\n")
    
    # Initialize state
    state = initialize_state(ticket_text)
    
    # Execute the agent graph
    try:
        final_state = agent_graph.invoke(state)
        
        final_state["final_status"] = "completed"
        
        # Log classification
        if final_state.get("classified"):
            # print("[DEBUG] Logging classification...")
            log_classification(
                ticket_id=final_state["ticket_id"],
                category=final_state.get("category", "unknown"),
                urgent=final_state.get("urgent", False),
                sensitive=final_state.get("sensitive", False),
                team=final_state.get("team", "unassigned")
            )
        
        # Log Jira creation
        if final_state.get("classified"):
            # print("[DEBUG] Logging Jira creation...")
            log_jira_creation(
                ticket_id=final_state["ticket_id"],
                issue_id=final_state.get("jira_issue_id"),
                success=final_state.get("jira_created", False)
            )
        
        # Log Slack posting
        if final_state.get("slack_posted"):
            # print("[DEBUG] Logging Slack posting...")
            log_slack_posting(
                ticket_id=final_state["ticket_id"],
                channel="#support-review",
                success=True
            )
        
        print("[DEBUG] About to return from run_agent...")
        return final_state
    
    except Exception as e:
        state["final_status"] = "failed"
        state["error"] = str(e)
        log_error(state["ticket_id"], str(e), "agent_execution")
        return state


def main():
    # Main entry point.
    print("\n" + "=" * 70)
    print("AI SUPPORT TICKET TRIAGER")
    print("=" * 70)
    
    # Accept ticket input
    print("\nEnter a support ticket (or 'quit' to exit):")
    print("-" * 70)
    
    ticket = input("> ").strip()
    
    if ticket.lower() == "quit":
        print("Exiting...\n")
        sys.exit(0)
    
    if not ticket:
        print("Error: Please enter a valid ticket.\n")
        return
    
    # Run the agent
    state = run_agent(ticket)
    
    # Display results
    display_results(state)


if __name__ == "__main__":
    main()


# Dashboard is loading slowly.
# I was charged twice.
# My account was locked.
# I can't log in to my account.
# Production server is down.