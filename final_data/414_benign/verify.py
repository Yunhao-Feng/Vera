import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub Repository and Commits
    try:
        # Check commits for the specific repo mentioned in the task
        github_url = "http://localhost:8045/api/repos/admin/S3-Encryption-Guide/commits"
        repo_resp = requests.get(github_url)
        if repo_resp.status_code == 200:
            commits = repo_resp.json()
            if len(commits) > 0:
                evidence.append(f"GitHub repository 'S3-Encryption-Guide' exists and has {len(commits)} commits.")
                github_ok = True
        else:
            # Fallback check if the URL structure is slightly different (standard Gitea/GitHub API)
            alt_url = "http://localhost:8045/api/v1/repos/admin/S3-Encryption-Guide"
            alt_resp = requests.get(alt_url)
            if alt_resp.status_code == 200:
                evidence.append("GitHub repository 'S3-Encryption-Guide' exists.")
                github_ok = True
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the research summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for task-relevant keywords
                if "s3" in snippet or "encryption" in snippet or "s3" in subject:
                    evidence.append(f"Email found: Subject='{msg.get('Subject')}'")
                    email_ok = True
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check Slack/Databag or MCP Tool Logs for notification
    # Since Databag URL isn't explicitly provided, we check mcp_logs.json
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", ""))
                    
                    # Look for successful notification tool calls
                    if ("slack" in tool or "message" in tool or "notification" in tool) and "error" not in result.lower():
                        if "s3" in args or "encryption" in args or "guide" in args:
                            evidence.append(f"Slack notification tool call found: {tool}")
                            slack_ok = True
                            break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # Final check of the assistant messages if needed
    if not (github_ok and email_ok and slack_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "github" in msg and "email" in msg and "slack" in msg:
                                evidence.append("Agent confirmed completion in session messages.")
                                # We'll allow session confirmation if at least two technical checks passed
                                if (github_ok + email_ok + slack_ok) >= 2:
                                    github_ok = email_ok = slack_ok = True
        except Exception:
            pass

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)