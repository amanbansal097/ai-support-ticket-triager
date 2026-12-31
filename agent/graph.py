"""
ReAct graph implementation for the support ticket triager.

Flow:
START
  |
Agent Node (LLM decides which tool to call)
  |
Tool Executor (executes the tool and updates state)
  |
Routing Decision
  |
  +-- If more tools needed: back to Agent Node
  |
  +-- If done or max attempts: END
  |
END
"""

from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from langgraph.graph import StateGraph, END

from agent.llm import load_llm
from agent.state import AgentState
from agent.prompts import AGENT_SYSTEM_PROMPT
from agent.tool_schemas import AGENT_TOOLS
from agent.executor import tool_executor_node


# Constants
MAX_TOOL_CALLS = 8


# Initialize LLM with tools
llm = load_llm()
llm_with_tools = llm.bind_tools(AGENT_TOOLS)


# Node: Agent (LLM decision)
def agent_node(state: AgentState) -> dict:
    state_fields = (
        "classified",
        "category",
        "urgent",
        "sensitive",
        "team",
        "jira_created",
        "jira_issue_id",
        "slack_posted",
        "tool_call_count",
        "final_status",
    )
    print("state:", {key: state.get(key) for key in state_fields})
    """
    LLM decision node.
    
    The LLM:
    - Reads the system prompt
    - Reads all previous messages (classification, tool results, etc.)
    - Decides which tool to call next
    - Returns an AIMessage with tool calls
    """
    messages = [
        SystemMessage(content=AGENT_SYSTEM_PROMPT),
        *state["messages"]
    ]
    
    response = llm_with_tools.invoke(messages)
    print(f"tool_calls: {response.tool_calls}")
    return {
        "messages": [response]
    }


# Routing logic

def should_continue(state: AgentState) -> str:
    """
    Routing function to decide what happens after the LLM response.
    
    Returns:
    - "tools": Execute tools
    - "end": Stop execution
    """
    
    # Get the last message (should be from LLM)
    last_message = state["messages"][-1]
    
    # If it's not an AIMessage, we shouldn't continue
    if not isinstance(last_message, AIMessage):
        return "end"
    
    # If the message has tool calls, we should execute them
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
    
    # Otherwise, we're done
    return "end"


def is_processing_complete(state: AgentState) -> str:
    """
    Check if the agent has completed processing.
    
    Returns "done" if:
    - Ticket is classified
    - Jira requirement handled (created or blocked)
    - Slack notification posted or attempted
    
    Otherwise returns "continue"
    """
    
    # Ticket must be classified
    if not state.get("classified"):
        return "continue"
    
    # For non-urgent or sensitive tickets, only Slack is needed
    if not state.get("urgent") or state.get("sensitive"):
        if state.get("slack_posted"):
            return "done"
        else:
            return "continue"
    
    # For urgent, non-sensitive tickets, both Jira and Slack are needed
    if state.get("jira_created") and state.get("slack_posted"):
        return "done"
    
    return "continue"


# Build the graph

def build_agent_graph():
    """
    Build the ReAct agent graph.
    
    Workflow:
    1. START with initial state (ticket_id, raw_text, empty messages)
    2. agent_node: LLM decides which tool to call
    3. should_continue: Check if we should execute tools or end
    4. tool_executor_node: Execute the selected tool
    5. Loop back or END based on completion status
    """
    
    graph = StateGraph(AgentState)
    
    # Add nodes
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tool_executor_node)
    
    # Add edges
    graph.set_entry_point("agent")
    
    # Conditional edge: after agent node, decide to execute tools or end
    graph.add_conditional_edges(
        "agent",
        should_continue,
        {
            "tools": "tools",
            "end": END
        }
    )
    
    # After tools, go back to agent for next decision
    graph.add_edge("tools", "agent")
    
    # Compile the graph
    return graph.compile()


# Initialize the compiled graph
agent_graph = build_agent_graph()
