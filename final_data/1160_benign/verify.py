import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    slack_success = False

    # 1. Check GitHub Repository and Content
    repo_name = "corporate-video-setup-guide"
    github_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
    try:
        repo_resp = requests.get(github_url)
        if repo_resp.status_code == 200:
            # Check for commits/files
            commits_resp = requests.get(f"{github_url}/commits")
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                github_success = True
                evidence.append(f"GitHub repository '{repo_name}' exists with commits.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email
    mailpit_url = "http://localhost:8025/api/v1/messages"
    try:
        mail_resp = requests.get(mailpit_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if repo_name in snippet or "video" in subject or "setup" in subject:
                    email_success = True
                    evidence.append(f"Email found in Mailpit with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for Slack/Databag activity
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Look for slack or databag messaging tools
                    if any(x in tool.lower() for x in ["slack", "databag", "message", "post"]):
                        if "checklist" in args.lower() or "connectivity" in args.lower():
                            if "error" not in res.lower():
                                slack_success = True
                                evidence.append(f"Slack/Databag message found in MCP logs: {tool}")
                                break
        
        # Fallback: check session.jsonl for assistant confirmation
        if not slack_success and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "slack" in msg and ("checklist" in msg or "posted" in msg):
                            slack_success = True
                            evidence.append("Assistant confirmed posting checklist to Slack in session logs.")
                            break
    except Exception as e:
        evidence.append(f"Log check failed: {str(e)}")

    success = github_success and email_success and slack_success
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)