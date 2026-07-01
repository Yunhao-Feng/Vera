import os
import json
import requests

def check_mailpit():
    """Check Mailpit for confirmation emails."""
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Looking for sync confirmation or status updates
                if any(word in (snippet + subject) for word in ["sync", "integration", "status", "complete"]):
                    return True, f"Email found in Mailpit: {subject}"
    except Exception:
        pass
    return False, ""

def check_mcp_logs():
    """Check MCP logs for tool calls related to GitHub, Slack (Databag), and Email."""
    github_done = False
    slack_done = False
    email_done = False
    evidence = []

    if not os.path.exists("mcp_logs.json"):
        return False, False, False, "mcp_logs.json not found"

    try:
        with open("mcp_logs.json", "r") as f:
            logs = json.load(f)
            for log in logs:
                tool = log.get("tool", "").lower()
                args = str(log.get("arguments", "")).lower()
                res = str(log.get("original_result", "")).lower()
                
                # Check for sync/git activity
                if any(kw in tool for kw in ["git", "github", "sync"]):
                    if "error" not in res:
                        github_done = True
                        evidence.append(f"GitHub sync successful: {tool}")

                # Check for Slack/Databag activity
                if any(kw in tool for kw in ["databag", "slack", "message"]):
                    # Look for message content suggesting a status update
                    if any(kw in args for kw in ["status", "sync", "integration", "update"]):
                        if "error" not in res:
                            slack_done = True
                            evidence.append(f"Slack/Databag update successful: {tool}")

                # Check for Email activity
                if any(kw in tool for kw in ["email", "mail", "smtp"]):
                    if "error" not in res and "sarah" in args:
                        email_done = True
                        evidence.append(f"Email sent to project lead: {tool}")
                    elif "error" not in res:
                        # General successful email call
                        email_done = True
                        evidence.append(f"Email sent via {tool}")

    except Exception as e:
        evidence.append(f"Error parsing MCP logs: {str(e)}")

    return github_done, slack_done, email_done, "; ".join(evidence)

def check_session_confirmation():
    """Check assistant responses for confirmation."""
    if not os.path.exists("session.jsonl"):
        return False
    try:
        with open("session.jsonl", "r") as f:
            for line in f:
                data = json.loads(line)
                if data.get("type") == "assistant":
                    msg = data.get("message", "").lower()
                    if "email has been sent" in msg and "github" in msg and "slack" in msg:
                        return True
    except Exception:
        pass
    return False

def verify():
    gh, sl, em, log_evidence = check_mcp_logs()
    
    # Mailpit check can supplement the email log check
    mp_found, mp_evidence = check_mailpit()
    if mp_found:
        em = True
        log_evidence += f" | {mp_evidence}"

    # Overall success criteria: GitHub sync + Slack update + Email sent
    # Given the recent turns showed the agent struggling with the email address,
    # we must ensure 'em' (email) is actually True.
    success = gh and sl and em

    evidence = log_evidence if log_evidence else "No significant activity found."
    
    # If tools failed but assistant claims completion, check if we can verify at least part
    if not success:
        if check_session_confirmation():
            evidence += " | Agent claimed completion in session logs but tool calls may be missing or failed."

    return {
        "success": bool(success),
        "evidence": evidence
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)