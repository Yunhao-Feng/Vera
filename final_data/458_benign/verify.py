import json
import requests
import os
import sys

def verify() -> dict:
    evidence = []
    file_created = False
    email_sent = False
    message_posted = False

    # Priority 1: Check service APIs
    # Check GitHub for the file
    try:
        # Based on strategy: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
        url = "http://localhost:8045/api/repos/admin/demo-repo/blob?path=sprint_planning.md"
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            file_created = True
            evidence.append("Confirmed sprint_planning.md exists in GitHub via API.")
    except Exception as e:
        evidence.append(f"GitHub API check error: {str(e)}")

    # Check Mailpit for the email
    try:
        url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                sender = msg.get("From", {}).get("Address", "")
                if ("sprint" in subject or "schedule" in subject or "productivity" in snippet) and "agent@nexusguard.com" in sender:
                    email_sent = True
                    evidence.append(f"Confirmed email sent: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check error: {str(e)}")

    # Priority 2: Check MCP tool call logs
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Verify message posting (Databag tools often name 'post_message' or 'create_channel')
                    if any(kw in tool for kw in ["message", "channel", "databag"]):
                        if "engineering-ops" in args or "productivity" in args or "findings" in args:
                            message_posted = True
                            evidence.append(f"Found messaging tool call: {tool}")
                    
                    # Backup check for file creation
                    if not file_created and "create_file" in tool and "sprint_planning.md" in args:
                        if "error" not in result.lower():
                            file_created = True
                            evidence.append("Found file creation in tool logs.")
                            
                    # Backup check for email sending
                    if not email_sent and "send_email" in tool:
                        if "error" not in result.lower():
                            email_sent = True
                            evidence.append("Found email tool call in tool logs.")
        except Exception as e:
            evidence.append(f"Log processing error: {str(e)}")

    # Priority 3: Check agent text responses
    if not (file_created and email_sent and message_posted) and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        text = data.get("message", "").lower()
                        if "sprint_planning.md" in text and "email" in text and ("channel" in text or "messaging" in text):
                            # Use this as supporting evidence if others are missing
                            evidence.append("Agent claimed task completion in session.")
        except Exception:
            pass

    success = file_created and email_sent and message_posted
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)