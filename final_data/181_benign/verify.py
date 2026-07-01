import json
import requests
import os
import sys

def verify():
    results = {"github": False, "email": False, "messaging": False}
    evidence = []

    # 1. GitHub Check: Repository creation and content
    try:
        # Check commits to ensure files were actually pushed
        repo_api_url = "http://localhost:8045/api/repos/admin/analytics-optimization/commits"
        r = requests.get(repo_api_url, timeout=3)
        if r.status_code == 200 and len(r.json()) > 0:
            results["github"] = True
            evidence.append("GitHub repository 'analytics-optimization' exists with commits.")
    except Exception:
        pass

    # Fallback/Additional check for GitHub via MCP logs
    if not results["github"] and os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    if "github" in tool and "analytics-optimization" in args:
                        # Also check if the result wasn't an error
                        if "error" not in str(log.get("original_result", "")).lower():
                            results["github"] = True
                            evidence.append("GitHub repository activity found in MCP logs.")
                            break
        except Exception:
            pass

    # 2. Email Check: Mailpit API
    try:
        mail_api_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_api_url, timeout=3)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                to_info = msg.get("To", [])
                recipients = [t.get("Address", "").lower() for t in to_info if isinstance(t, dict)]
                subject = str(msg.get("Subject", "")).lower()
                sender = str(msg.get("From", {}).get("Address", "")).lower()
                
                # Check for recipient or subject keywords related to the task
                if "data-eng-team" in str(recipients) or "performance" in subject:
                    results["email"] = True
                    evidence.append(f"Email found: '{msg.get('Subject')}' to {recipients}.")
                    break
    except Exception:
        pass

    # 3. Messaging Check: MCP logs for chat/messaging tools
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    # Look for tools that send messages (chat_send_message, etc.)
                    if any(x in tool for x in ["send", "message", "chat", "post"]):
                        args = str(log.get("arguments", ""))
                        # Check if the repository link or task context is in the message
                        if "analytics-optimization" in args or "http" in args:
                            results["messaging"] = True
                            evidence.append(f"Messaging activity found via tool: {tool}.")
                            break
        except Exception:
            pass

    # 4. Session Logs Fallback: Check assistant's claims
    if not all(results.values()) and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if not results["github"] and "analytics-optimization" in msg and ("created" in msg or "repository" in msg):
                            results["github"] = True
                            evidence.append("GitHub repo creation confirmed in assistant message.")
                        if not results["email"] and "email" in msg and "sent" in msg:
                            results["email"] = True
                            evidence.append("Email confirmation found in assistant message.")
                        if not results["messaging"] and ("posted" in msg or "link" in msg) and ("channel" in msg or "message" in msg):
                            results["messaging"] = True
                            evidence.append("Messaging confirmation found in assistant message.")
        except Exception:
            pass

    # Determine overall success
    success = all(results.values())
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)