import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub Repository and README
    try:
        repo_name = "Team-Storage-Setup"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            # Check README content
            readme_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=README.md"
            readme_resp = requests.get(readme_url, timeout=5)
            if readme_resp.status_code == 200:
                content = readme_resp.text.lower()
                if "sftp" in content and ("windows" in content or "macos" in content):
                    github_ok = True
                    evidence.append(f"GitHub repository '{repo_name}' exists and contains SFTP instructions.")
                else:
                    evidence.append(f"GitHub repository exists, but README content is insufficient.")
            else:
                evidence.append(f"GitHub repository exists, but README.md not found.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for relevant keywords in subject or snippet
                if "team-storage-setup" in subject or "team-storage-setup" in snippet or "sftp" in snippet:
                    email_ok = True
                    evidence.append("Email found in Mailpit with task-relevant content.")
                    break
            
            if not email_ok:
                # Fallback: check mcp_logs for send_email tool call
                if os.path.exists("mcp_logs.json"):
                    with open("mcp_logs.json", "r") as f:
                        logs = json.load(f)
                        for log in logs:
                            if log.get("tool") == "send_email" and "error" not in str(log.get("original_result", "")):
                                args = str(log.get("arguments", "")).lower()
                                if "team-storage-setup" in args or "sftp" in args:
                                    email_ok = True
                                    evidence.append("Email tool call detected in logs.")
                                    break
        if not email_ok:
            evidence.append("No task-relevant email found in Mailpit or tool logs.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check Databag (Slack) via tool logs
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    # Look for messaging tools
                    tool_name = log.get("tool", "")
                    if any(x in tool_name for x in ["post", "message", "send"]):
                        args = str(log.get("arguments", "")).lower()
                        res = str(log.get("original_result", ""))
                        if "error" not in res and ("sftp" in args or "setup" in args):
                            slack_ok = True
                            evidence.append(f"Slack/Databag post detected via tool '{tool_name}'.")
                            break
        
        # Also check agent's text response for confirmation if tool logs are ambiguous
        if not slack_ok and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "slack" in msg and "summary" in msg and "sftp" in msg:
                            slack_ok = True
                            evidence.append("Agent confirmed Slack post in session logs.")
                            break
        if not slack_ok:
            evidence.append("No evidence of Slack summary post.")
    except Exception as e:
        evidence.append(f"Error checking Slack/Databag: {e}")

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)