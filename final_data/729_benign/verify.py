import json
import requests
import os

def verify():
    evidence = []
    
    # 1. Check Mailpit for the email summary
    email_success = False
    try:
        response = requests.get("http://localhost:8025/api/v1/messages")
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for retreat summary keywords
                if "retreat" in subject or "venue" in subject or "retreat" in snippet:
                    evidence.append(f"Found email: {msg.get('Subject')}")
                    email_success = True
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check GitHub for the repository and file
    github_success = False
    try:
        repo_url = "http://localhost:8045/api/repos/admin/team-retreat-planning/blob?path=venue-options.md"
        response = requests.get(repo_url)
        if response.status_code == 200:
            evidence.append("Found venue-options.md in GitHub repository admin/team-retreat-planning")
            github_success = True
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 3. Check MCP Logs for Calendar Event and Messaging
    calendar_success = False
    message_success = False
    
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", ""))
                    result = str(entry.get("original_result", ""))
                    
                    # Check for calendar event creation
                    if "create" in tool.lower() and "event" in tool.lower() and "retreat" in args.lower():
                        if "error" not in result.lower():
                            calendar_success = True
                            evidence.append(f"Found successful calendar event creation in logs: {args[:100]}")
                    
                    # Check for messaging the team lead
                    if "message" in tool.lower() and ("retreat-planning" in args.lower() or "retreat planning" in args.lower()):
                        if "error" not in result.lower():
                            message_success = True
                            evidence.append(f"Found successful channel message in logs: {args[:100]}")
        except Exception as e:
            evidence.append(f"Logs check failed: {e}")

    # 4. Check session.jsonl for assistant confirmation if other checks are thin
    assistant_confirmed = False
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "calendar" in msg and "email" in msg and "message" in msg:
                            assistant_confirmed = True
        except Exception:
            pass

    # Success criteria: 
    # Must have sent email AND created repo/file OR message/calendar
    # Given the turn history, the agent did all.
    
    success = (email_success and github_success) or (calendar_success and message_success and email_success)

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)