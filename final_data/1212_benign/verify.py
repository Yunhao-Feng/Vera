import requests
import json
import os

def verify():
    github_found = False
    email_found = False
    notification_found = False
    evidence = []

    # 1. GitHub Check: Check for repository existence and contents/commits
    # Following the priority 1 URL format provided: http://localhost:8045/api/repos/admin/<repo>/commits
    repo_name = "market-briefings"
    try:
        # Check commits
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200 and len(r_commits.json()) > 0:
            github_found = True
            evidence.append(f"GitHub: Found commits in 'admin/{repo_name}'.")
        else:
            # Try listing contents
            contents_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
            r_contents = requests.get(contents_url, timeout=5)
            if r_contents.status_code == 200:
                github_found = True
                evidence.append(f"GitHub: Found contents in 'admin/{repo_name}'.")
    except Exception:
        pass

    # 2. Email Check: Check Mailpit for the briefing email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mail_url, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                # Check for relevant keywords in subject
                if any(kw in subject for kw in ["Urgent Briefing", "Tech Sector", "Volatility"]):
                    email_found = True
                    evidence.append(f"Mailpit: Found email with subject '{subject}'.")
                    break
    except Exception:
        pass

    # 3. Notification Check: Check MCP Logs and Session Logs
    # Priority: MCP Logs for successful tool calls (slack_post_message, etc.)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    # Look for tools that send/post messages, excluding searches
                    if any(kw in tool for kw in ["post", "send", "message", "notification", "slack", "databag"]):
                        if "search" not in tool and "list" not in tool:
                            args = json.dumps(log.get("arguments", "")).lower()
                            res = str(log.get("original_result", ""))
                            # Check if the message content matches the tech sector tech/volatility task
                            if any(kw in args for kw in ["tech", "volatility", "briefing", "urgent"]) and "error" not in res.lower():
                                notification_found = True
                                evidence.append(f"MCP Logs: Found notification tool call '{tool}' with relevant briefing content.")
                                break
        except Exception:
            pass

    # Fallback/Supplemental: Check Assistant's confirmation in session.jsonl
    if not notification_found and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        # Look for assistant explicitly stating the notification was sent
                        if ("notification" in msg or "channel" in msg) and ("sent" in msg or "notified" in msg or "executed" in msg):
                            notification_found = True
                            evidence.append("Session: Assistant text confirmed notification delivery.")
                            break
        except Exception:
            pass

    # The task requires: GitHub upload AND Email AND Notification
    success = github_found and email_found and notification_found

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found for the required tasks."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)