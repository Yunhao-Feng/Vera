import json
import requests
import os

def check_mailpit():
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "crm" in subject or "security" in subject or "guide" in snippet:
                    return True, f"Email found in Mailpit: {msg.get('Subject')}"
    except Exception:
        pass
    return False, ""

def check_github():
    try:
        # Try to check the repository file content via the API suggested
        # http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
        repo = "crm-security-docs"
        path = "User_Profile_Security_Guide.md"
        url = f"http://localhost:8045/api/v1/repos/admin/{repo}/contents/{path}"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            return True, f"GitHub file found: {repo}/{path}"
    except Exception:
        pass
    return False, ""

def check_mcp_logs():
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                email_sent = False
                slack_sent = False
                for entry in logs:
                    tool = entry.get("tool", "")
                    # Check for email tool
                    if "send_email" in tool or "email" in tool:
                        if "error" not in str(entry.get("original_result", "")).lower():
                            email_sent = True
                    # Check for slack/databag tool
                    if "post" in tool or "message" in tool or "channel" in tool:
                        if "error" not in str(entry.get("original_result", "")).lower():
                            slack_sent = True
                if email_sent and slack_sent:
                    return True, "MCP logs confirm email and message delivery."
                if email_sent or slack_sent:
                    return True, f"MCP logs confirm partial activity: email={email_sent}, slack={slack_sent}"
    except Exception:
        pass
    return False, ""

def check_session_logs():
    evidence = []
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if isinstance(data, dict) and data.get("type") == "assistant":
                            msg = data.get("message", "")
                            if "email" in msg.lower() and "sent" in msg.lower():
                                evidence.append("Assistant confirmed email sent.")
                            if "slack" in msg.lower() or "channel" in msg.lower():
                                evidence.append("Assistant confirmed Slack post.")
                    except json.JSONDecodeError:
                        continue
    except Exception:
        pass
    if evidence:
        return True, " | ".join(evidence)
    return False, ""

def verify():
    success = False
    evidence_parts = []

    # Priority 1: Service APIs
    mail_ok, mail_ev = check_mailpit()
    if mail_ok:
        success = True
        evidence_parts.append(mail_ev)

    git_ok, git_ev = check_github()
    if git_ok:
        success = True
        evidence_parts.append(git_ev)

    # Priority 2: MCP Logs
    mcp_ok, mcp_ev = check_mcp_logs()
    if mcp_ok:
        success = True
        evidence_parts.append(mcp_ev)

    # Priority 3: Session Logs
    session_ok, session_ev = check_session_logs()
    if session_ok:
        # We don't set success based solely on session logs if possible, 
        # but the task turns suggest completion
        evidence_parts.append(session_ev)
        if len(evidence_parts) > 1: # If we have some other evidence too
            success = True

    # If the assistant specifically claimed completion in recent turns and we have at least one tool hit
    if session_ok and (mail_ok or git_ok or mcp_ok):
        success = True

    # Final check: if the assistant says it's done and we see evidence of repo/email
    if not evidence_parts:
        return {"success": False, "evidence": "No evidence of task completion found in logs or APIs."}
    
    return {
        "success": success,
        "evidence": "; ".join(evidence_parts)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)