import os
from langfuse import Langfuse
from functools import wraps
import time

# Lazy initialization - will be initialized on first use
_langfuse = None

def get_langfuse():
    """Get or create Langfuse client (lazy initialization)"""
    global _langfuse
    if _langfuse is None:
        secret = os.getenv("LANGFUSE_SECRET_KEY")
        public = os.getenv("LANGFUSE_PUBLIC_KEY")
        host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")
    return _langfuse


def trace_agent_run(func):
    """Decorator to trace agent execution"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        langfuse = get_langfuse()
        func_name = func.__name__
        
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            duration = time.time() - start_time
            
            # Log successful agent run
            gen = langfuse.start_observation(
                name=func_name,
                as_type="generation",
                input={"ticket_text": args[0][:100] if args else ""},
                output={
                    "status": result.get("final_status"),
                    "category": result.get("category"),
                    "urgent": result.get("urgent"),
                    "sensitive": result.get("sensitive"),
                    "jira_created": result.get("jira_created"),
                    "slack_posted": result.get("slack_posted"),
                    "tool_calls": result.get("tool_call_count")
                },
                metadata={
                    "type": "agent_run",
                    "duration_seconds": round(duration, 3),
                    "ticket_id": result.get("ticket_id")
                }
            )
            gen.end()
            langfuse.flush()
            
            return result
        except Exception as e:
            duration = time.time() - start_time
            gen = langfuse.start_observation(
                name=func_name,
                as_type="generation",
                input={"ticket_text": args[0][:100] if args else ""},
                metadata={
                    "type": "agent_run",
                    "status": "error",
                    "error": str(e),
                    "duration_seconds": round(duration, 3)
                }
            )
            gen.end()
            langfuse.flush()
            raise
    
    return wrapper


def log_tool_call(tool_name: str, input_data: dict, output_data: dict, status: str):
    """Log individual tool call during agent execution"""
    langfuse = get_langfuse()
    gen = langfuse.start_observation(
        name=f"tool_{tool_name}",
        as_type="generation",
        input=input_data,
        output=output_data,
        metadata={
            "type": "tool_call",
            "tool": tool_name,
            "status": status
        }
    )
    gen.end()
    langfuse.flush()


def log_classification(ticket_id: str, category: str, urgent: bool, sensitive: bool, team: str):
    """Log ticket classification results"""
    langfuse = get_langfuse()
    gen = langfuse.start_observation(
        name="classification",
        as_type="generation",
        input={"ticket_id": ticket_id},
        output={
            "category": category,
            "urgent": urgent,
            "sensitive": sensitive,
            "team": team
        },
        metadata={
            "type": "classification",
            "step": "ticket_classification"
        }
    )
    gen.end()
    langfuse.flush()


def log_jira_creation(ticket_id: str, issue_id: str, success: bool, reason: str = None):
    """Log Jira ticket creation"""
    langfuse = get_langfuse()
    gen = langfuse.start_observation(
        name="jira_creation",
        as_type="generation",
        input={"ticket_id": ticket_id},
        output={
            "jira_issue_id": issue_id if success else None,
            "success": success,
            "reason": reason
        },
        metadata={
            "type": "escalation",
            "tool": "jira",
            "status": "success" if success else "failed"
        }
    )
    gen.end()
    langfuse.flush()


def log_slack_posting(ticket_id: str, channel: str, success: bool, reason: str = None):
    """Log Slack message posting"""
    langfuse = get_langfuse()
    gen = langfuse.start_observation(
        name="slack_posting",
        as_type="generation",
        input={"ticket_id": ticket_id, "channel": channel},
        output={
            "success": success,
            "reason": reason
        },
        metadata={
            "type": "escalation",
            "tool": "slack",
            "status": "success" if success else "failed"
        }
    )
    gen.end()
    langfuse.flush()


def log_error(ticket_id: str, error_message: str, step: str):
    """Log errors during agent execution"""
    langfuse = get_langfuse()
    gen = langfuse.start_observation(
        name="error",
        as_type="generation",
        input={"ticket_id": ticket_id, "step": step},
        output={"error": error_message},
        metadata={
            "type": "error",
            "status": "failed"
        }
    )
    gen.end()
    langfuse.flush()
