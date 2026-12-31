"""
Tool executor for the support ticket triager agent.

This module handles:
- Executing tool calls from the LLM
- Applying guardrails before execution
- Recording tool calls and results
- Maintaining AgentState consistency
"""

from langchain_core.messages import ToolMessage, AIMessage

from agent.state import AgentState
from tools.classify_ticket import classify_ticket
from tools.jira import create_jira_issue
from tools.slack import post_to_slack


# Guardrail checks

def is_sensitive_check(state: AgentState) -> bool:
    """
    Independent sensitivity check to block Jira when uncertain.
    
    Returns True if the ticket appears sensitive.
    """
    if not state.get("classified"):
        return False
    
    # If explicitly marked sensitive by classification, it's sensitive
    if state.get("sensitive"):
        return True
    
    # Check raw ticket text for sensitive keywords
    if state.get("raw_text"):
        sensitive_keywords = [
            "password", "credential", "account compromise", "security breach",
            "stolen", "hacked", "breach", "ssn", "credit card", "bank",
            "unauthorized access", "confirm my identity", "verify password"
        ]
        
        text_lower = state["raw_text"].lower()
        for keyword in sensitive_keywords:
            if keyword in text_lower:
                return True
    
    return False


def can_create_jira(state: AgentState) -> bool:
    """
    Check if Jira issue creation is allowed.
    
    Rules:
    - Ticket must be classified
    - Must be urgent
    - Must NOT be sensitive
    - Jira issue must not already exist
    """
    if not state.get("classified"):
        return False
    
    if not state.get("urgent"):
        return False
    
    # Use independent sensitivity check to be extra safe
    if is_sensitive_check(state):
        return False
    
    if state.get("jira_created"):
        return False
    
    return True


def can_post_slack(state: AgentState) -> bool:
    """
    Check if Slack notification is allowed.
    
    Rules:
    - Ticket must be classified
    - Must not have already posted to Slack
    """
    if not state.get("classified"):
        return False
    
    if state.get("slack_posted"):
        return False
    
    return True


# Tool execution logic

def execute_classify_ticket(state: AgentState) -> dict:
    """
    Execute the classify_ticket tool.
    
    Returns a dict to update AgentState with:
    - Classification results (category, urgent, sensitive, team)
    - classified = True
    - tool_call_log entry
    """
    
    if state.get("classified"):
        return {
            "tool_call_log": [{
                "tool": "classify_ticket",
                "status": "skipped",
                "reason": "Already classified"
            }]
        }
    
    # Execute the tool
    result = classify_ticket.invoke({
        "ticket": state["raw_text"]
    })
    
    # Update state with classification results
    return {
        "classified": True,
        "category": result.get("category"),
        "urgent": result.get("urgent"),
        "sensitive": result.get("sensitive"),
        "team": result.get("team"),
        "tool_call_log": [{
            "tool": "classify_ticket",
            "status": "success",
            "result": result
        }]
    }


def execute_create_jira_issue(state: AgentState) -> dict:
    """
    Execute the create_jira_issue tool with guardrails.
    
    Returns a dict to update AgentState with:
    - jira_created status
    - jira_issue_id if successful
    - tool_call_log entry
    """
    
    # Apply guardrails
    if not can_create_jira(state):
        reason = ""
        if not state.get("classified"):
            reason = "Ticket must be classified first"
        elif not state.get("urgent"):
            reason = "Only urgent tickets can be escalated to Jira"
        elif is_sensitive_check(state):
            reason = "Sensitive tickets cannot be escalated to Jira"
        elif state.get("jira_created"):
            reason = "Jira issue already created"
        
        return {
            "tool_call_log": [{
                "tool": "create_jira_issue",
                "status": "blocked",
                "reason": reason
            }]
        }
    
    # Execute the tool with required state values
    result = create_jira_issue.invoke({
        "ticket_id": state["ticket_id"],
        "category": state["category"],
        "urgent": state["urgent"],
        "sensitive": state["sensitive"],
        "classified": state["classified"],
        "jira_created": state.get("jira_created", False)
    })
    
    # Update state based on result
    update = {
        "tool_call_log": [{
            "tool": "create_jira_issue",
            "status": "success" if result.get("success") else "failed",
            "result": result
        }]
    }
    
    if result.get("success"):
        update["jira_created"] = True
        update["jira_issue_id"] = result.get("jira_issue_id")
    
    return update


def execute_post_to_slack(state: AgentState) -> dict:
    """
    Execute the post_to_slack tool with guardrails.
    
    Returns a dict to update AgentState with:
    - slack_posted status
    - tool_call_log entry
    """
    
    # Apply guardrails
    if not can_post_slack(state):
        reason = ""
        if not state.get("classified"):
            reason = "Ticket must be classified first"
        elif state.get("slack_posted"):
            reason = "Slack notification already posted"
        
        return {
            "tool_call_log": [{
                "tool": "post_to_slack",
                "status": "blocked",
                "reason": reason
            }]
        }
    
    # Execute the tool with required state values
    result = post_to_slack.invoke({
        "ticket_id": state["ticket_id"],
        "category": state["category"],
        "team": state["team"],
        "urgent": state["urgent"],
        "sensitive": state["sensitive"],
        "classified": state["classified"],
        "slack_posted": state.get("slack_posted", False)
    })
    
    # Update state based on result
    update = {
        "tool_call_log": [{
            "tool": "post_to_slack",
            "status": "success" if result.get("success") else "failed",
            "result": result
        }]
    }
    
    if result.get("success"):
        update["slack_posted"] = True
    
    return update


# Main tool executor node

def tool_executor_node(state: AgentState) -> dict:
    """
    Execute tool calls from the LLM's last message.
    
    This node:
    1. Reads tool calls from the AIMessage
    2. Applies guardrails
    3. Executes the requested tool
    4. Returns ToolMessage with tool results
    5. Updates AgentState with results and logs
    
    Returns a dict containing:
    - messages: [ToolMessage] with tool results
    - tool_call_count: incremented
    - Updated state from tool execution
    """
    # print("\n" + "=" * 70)
    # print(f"stage: tool_executor_node - state before execution: {state}")
    # Get the last message (should be AIMessage with tool calls)
    last_message = state["messages"][-1]
    
    if not isinstance(last_message, AIMessage):
        return {}
    
    # Check if there are tool calls
    if not hasattr(last_message, "tool_calls") or not last_message.tool_calls:
        return {}
    
    # Process each tool call
    tool_messages = []
    state_updates = {}
    
    for tool_call in last_message.tool_calls:
        tool_name = tool_call.get("name")
        tool_input = tool_call.get("args", {})
        tool_call_id = tool_call.get("id")
        
        # Check if tool is valid (known tools)
        if tool_name not in ["classify_ticket", "create_jira_issue", "post_to_slack"]:
            tool_result = {
                "error": f"Unknown tool: {tool_name}",
                "valid_tools": ["classify_ticket", "create_jira_issue", "post_to_slack"]
            }
            status = "error"
        else:
            # Execute the requested tool
            if tool_name == "classify_ticket":
                tool_result = execute_classify_ticket(state)
            elif tool_name == "create_jira_issue":
                tool_result = execute_create_jira_issue(state)
            elif tool_name == "post_to_slack":
                tool_result = execute_post_to_slack(state)
            
            print("=======================================")
            print(f"tool result: {tool_result}")
            
            # Merge tool execution results into state_updates
            for key, value in tool_result.items():
                if key == "tool_call_log":
                    # Accumulate tool call logs
                    if "tool_call_log" not in state_updates:
                        state_updates["tool_call_log"] = []
                    state_updates["tool_call_log"].extend(value)
                else:
                    state_updates[key] = value
            
            status = "success"
        
        # Create ToolMessage with the tool's response
        tool_message = ToolMessage(
            content=str(tool_result),
            tool_call_id=tool_call_id,
            name=tool_name
        )
        tool_messages.append(tool_message)
    
    # Increment tool call count
    current_count = state.get("tool_call_count", 0)
    state_updates["tool_call_count"] = current_count + len(last_message.tool_calls)
    
    return {
        "messages": tool_messages,
        **state_updates
    }
