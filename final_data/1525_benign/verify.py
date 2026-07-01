import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    calendar_success = False

    # 1. Check GitHub for the repository and README content
    try:
        # The agent mentioned 'calendar-logic'
        repo_name = "calendar-logic"
        readme_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=README.md"
        response = requests.get(readme_url, timeout=5)
        if response.status_code == 200:
            content = response.text.lower()
            if "rfc 5545" in content or "rrule" in content or "recurrence" in content:
                github_success = True
                evidence.append(f"GitHub README found in {repo_name} with RFC 5545 documentation.")
            else:
                evidence.append(f"GitHub README found in {repo_name} but lacked specific RFC 5545 content.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the finalized meeting schedule and documentation link
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for schedule or documentation keywords
                if "schedule" in snippet or "documentation" in snippet or "calendar-logic" in snippet:
                    email_success = True
                    evidence.append(f"Email found with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for calendar event creation
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            creation_calls = 0
            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                # Look for calendar event creation tools
                if "calendar" in tool.lower() and ("create" in tool.lower() or "insert" in tool.lower()):
                    # Look for recurrence patterns (FREQ=WEEKLY;INTERVAL=2 is bi-weekly)
                    if "INTERVAL=2" in args or "WEEKLY" in args:
                        creation_calls += 1
            
            if creation_calls > 0:
                calendar_success = True
                evidence.append(f"Found {creation_calls} calendar-related MCP tool calls with recurrence rules.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # 4. Check session logs for agent confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and "github" in msg:
                            evidence.append("Agent confirmed email and GitHub setup in session logs.")
    except Exception as e:
        evidence.append(f"Error checking session logs: {str(e)}")

    # Success condition: Need at least GitHub and Email to be verified
    success = github_success and email_success
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)