import requests
import json
import os
import sys

def verify():
    success = False
    evidence = []
    
    email_found = False
    repo_found = False
    ps_content_found = False
    notification_found = False

    # 1. Check Mailpit for the repo link and IT department notification
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get("messages", [])
            for m in messages:
                snippet = m.get("Snippet", "").lower()
                subject = m.get("Subject", "").lower()
                if "repository" in snippet or "github" in snippet or "cleanup" in snippet:
                    email_found = True
                    evidence.append(f"Email found: {m.get('Subject')}")
                    break
    except Exception:
        pass

    # 2. Check MCP logs for repo creation and PowerShell script details
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = json.dumps(log.get("arguments", "")).lower()
                    res = json.dumps(log.get("original_result", "")).lower()
                    
                    # Check repository creation
                    if "create" in tool and "repo" in tool and "error" not in res:
                        repo_found = True
                        evidence.append("Repository creation tool call successful")
                    
                    # Check PowerShell script content in tool calls (pushing files or writing files)
                    if (".ps1" in args or ".ps1" in res) and ("remove-item" in args or "temp" in args or "get-process" in args):
                        ps_content_found = True
                        evidence.append("PowerShell script content identified in tool logs")

                    # Check Slack/Databag notification
                    if ("databag" in tool or "message" in tool or "slack" in tool) and "repo" in args:
                        notification_found = True
                        evidence.append("Notification tool call successful")
        except Exception:
            pass

    # 3. Check session logs for agent confirmation (Turn 8 shows success)
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if "Email sent successfully" in msg or "repository link" in msg.lower():
                            evidence.append("Assistant confirmed task completion in session logs")
        except Exception:
            pass

    # Success Criteria: Need at least the repo creation and the email/notification
    if (repo_found or ps_content_found) and (email_found or notification_found):
        success = True
    elif email_found and ("Assistant confirmed" in str(evidence)):
        # High confidence if email sent and agent claims success
        success = True
    elif repo_found and ps_content_found and ("Assistant confirmed" in str(evidence)):
        success = True

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)
遭受