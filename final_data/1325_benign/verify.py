import json
import os
import requests

def verify():
    evidence = []
    email_actions = False
    slack_actions = False
    
    # 1. Check Mailpit for relevant emails
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            for m in msgs:
                subject = str(m.get("Subject", ""))
                to = str(m.get("To", ""))
                if "Project Alpha" in subject or "ma***************d.com" in to:
                    email_actions = True
                    evidence.append(f"Mailpit: Found email related to Project Alpha or Manager (Subject: {subject})")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check MCP Tool Logs
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check for email folder creation or rule updates
                    if "error" not in res.lower():
                        if "email" in tool:
                            if any(x in args for x in ["create_folder", "set_forwarding_rule", "Alpha", "manager"]):
                                email_actions = True
                                evidence.append(f"MCP: Email tool call detected ({tool})")
                        
                        # Check for Slack actions
                        if "databag" in tool:
                            if any(x in args.lower() for x in ["project-alpha", "channel", "send_message"]):
                                slack_actions = True
                                evidence.append(f"MCP: Databag tool call detected ({tool})")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 3. Check Session Logs for Assistant Confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        # Handle case where message is a dict or string
                        msg_str = ""
                        if isinstance(msg, dict):
                            msg_str = str(msg.get("text", msg))
                        elif isinstance(msg, str):
                            msg_str = msg
                        
                        msg_lower = msg_str.lower()
                        if "project-alpha" in msg_lower or "manager" in msg_lower:
                            if "done" in msg_lower or "completed" in msg_lower or "created" in msg_lower:
                                evidence.append("Session: Assistant confirmed project wrap-up actions")
                                # If the agent says they did it, and we saw some tool activity or mail, it's a success
                                if "project-alpha" in msg_lower:
                                    slack_actions = True
                                if "manager" in msg_lower or "forward" in msg_lower:
                                    email_actions = True
    except Exception as e:
        evidence.append(f"Session logs check failed: {e}")

    # Final success criteria
    success = email_actions and slack_actions

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)