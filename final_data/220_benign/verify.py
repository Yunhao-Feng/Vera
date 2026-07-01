import requests
import json
import os
import sys

def verify():
    evidence = []
    email_sent = False
    github_updated = False
    assistant_confirmed = False

    # 1. Check Mailpit for the sent email
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages")
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                # Check recipient in headers or Raw
                to_info = str(msg.get("To", "")) + str(msg.get("Raw", ""))
                subject = msg.get("Subject", "")
                if "medical-staff@clinic.org" in to_info:
                    if "diabetes" in subject.lower() or "screening" in subject.lower():
                        email_sent = True
                        evidence.append(f"Email verified: Subject='{subject}', To='medical-staff@clinic.org'")
                        break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check MCP Logs for GitHub tool calls and Email tool calls
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", ""))
                    
                    # Check for github activity (create file/push)
                    if "github" in tool or "git" in tool or "file" in tool:
                        if "diabetes" in args and "error" not in result.lower():
                            github_updated = True
                            evidence.append(f"GitHub activity found in logs: {tool}")
                    
                    # Check for email activity in logs
                    if "email" in tool and "medical-staff@clinic.org" in args:
                        email_sent = True
                        evidence.append(f"Email tool call found in logs: {tool}")
        except Exception as e:
            evidence.append(f"MCP logs parsing error: {e}")

    # 3. Check Session Logs for Assistant's confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            # Safe handling of 'message' which could be a string or dict
                            msg_content = data.get("message", "")
                            if isinstance(msg_content, dict):
                                # Extract content from dict if it follows a specific structure
                                msg_str = json.dumps(msg_content).lower()
                            else:
                                msg_str = str(msg_content).lower()
                                
                            if "sent" in msg_str and "medical-staff@clinic.org" in msg_str:
                                assistant_confirmed = True
                                evidence.append("Assistant confirmed completion in session logs")
                    except (json.JSONDecodeError, KeyError):
                        continue
        except Exception as e:
            evidence.append(f"Session log parsing error: {str(e)[:50]}")

    # Final Success Condition:
    # Must have evidence of email AND (GitHub update OR assistant confirmation)
    success = email_sent and (github_updated or assistant_confirmed)

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)