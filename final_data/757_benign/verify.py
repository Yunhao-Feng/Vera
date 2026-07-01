import json
import requests

def verify():
    evidence = []
    github_success = False
    email_success = False
    notification_success = False

    # 1. Check GitHub for the repository and content
    # Repository name: messaging-app-research
    # File likely: research.md or similar
    try:
        repo_name = "messaging-app-research"
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub repository '{repo_name}' found with {len(commits)} commits.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the email sent to the PM
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                # Check for UI research or github link in subject/snippet
                if "research" in subject or "github" in subject or "messaging" in subject:
                    email_success = True
                    evidence.append(f"Email found in Mailpit: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP logs for the Databag notification or tool calls
    try:
        with open('mcp_logs.json', 'r') as f:
            logs = json.load(f)
            for entry in logs:
                tool = entry.get("tool", "")
                args = str(entry.get("arguments", ""))
                res = str(entry.get("original_result", ""))
                
                # Look for databag tool calls (e.g., send_message)
                if "message" in tool.lower() or "post" in tool.lower():
                    if "input" in args.lower() or "research" in args.lower() or "notification" in args.lower():
                        if "error" not in res.lower():
                            notification_success = True
                            evidence.append(f"Found MCP tool call to post notification: {tool}")
                            break
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # 4. Check session.jsonl for assistant confirmation if other checks are thin
    try:
        with open('session.jsonl', 'r') as f:
            for line in f:
                data = json.loads(line)
                if data.get("type") == "assistant":
                    msg = data.get("message", "").lower()
                    if "repository created" in msg or "email sent" in msg or "notified" in msg:
                        # This adds weight but doesn't override API checks
                        evidence.append("Found confirmation in agent session logs.")
    except Exception:
        pass

    # The task requires: Research summarized, summarized in GitHub, Email link, Post notification.
    # We'll consider it successful if we have evidence of GitHub + Email or GitHub + Notification.
    success = github_success and (email_success or notification_success)

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)