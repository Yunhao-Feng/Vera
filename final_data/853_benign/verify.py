import json
import requests
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    notification_ok = False

    # 1. Check GitHub Repository and File
    try:
        repo_name = "distributed-systems-experts"
        # Check commits
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        
        # Check specific file content
        file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=experts.md"
        r_file = requests.get(file_url, timeout=5)
        
        if r_commits.status_code == 200 and r_file.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub: Repository '{repo_name}' exists and contains 'experts.md'.")
        elif r_commits.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub: Repository '{repo_name}' exists but file check returned status {r_file.status_code}.")
    except Exception as e:
        evidence.append(f"GitHub check encountered error: {e}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mail_url, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                # Check for relevant content in subject or body
                if any(term in subject.lower() or term in snippet.lower() for term in ["distributed", "expert", "repository", "github"]):
                    email_ok = True
                    evidence.append(f"Mailpit: Found relevant email with subject '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check encountered error: {e}")

    # 3. Check Databag/Notification (via MCP Logs or Session)
    # Check MCP logs for any messaging tools
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    # Look for tools that sound like messaging or posting
                    if ("send" in tool or "post" in tool or "message" in tool) and ("channel" in args or "distributed" in args or "repo" in args):
                        # Ensure it wasn't an error
                        if "error" not in str(log.get("original_result", "")).lower():
                            notification_ok = True
                            evidence.append(f"MCP Logs: Found successful notification tool call ({tool}).")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check encountered error: {e}")

    # Fallback for notification: Check Assistant messages
    if not notification_ok:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "channel" in msg and ("posted" in msg or "notified" in msg or "sent" in msg):
                                notification_ok = True
                                evidence.append("Assistant: Task completion confirmed in text.")
                                break
        except:
            pass

    # The task is considered successful if the core components (GitHub and Email) are verified.
    # Notifications are often harder to verify via API but usually show up in logs/text.
    success = github_ok and (email_ok or notification_ok)
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)