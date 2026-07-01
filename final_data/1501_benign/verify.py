import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. GitHub Check: Repository and File creation
    try:
        repo_name = "north-metro-5g-upgrade"
        # Check if repo exists
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            # Check for the upgrade plan file using the suggested endpoint
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=UPGRADE_PLAN.md"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub: Repository '{repo_name}' and file 'UPGRADE_PLAN.md' confirmed.")
            else:
                # If file check failed but repo exists, we check if any commits were made
                commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
                commits_resp = requests.get(commits_url, timeout=5)
                if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                    github_ok = True
                    evidence.append(f"GitHub: Repo '{repo_name}' exists with commits.")
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # 2. Email Check: Summary sent via Mailpit
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for m in messages:
                subj = m.get("Subject", "").lower()
                snippet = m.get("Snippet", "").lower()
                # Looking for task-specific keywords
                if any(kw in subj or kw in snippet for kw in ["5g", "upgrade", "metro", "latency"]):
                    email_ok = True
                    evidence.append(f"Mailpit: Found email with subject '{m.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 3. Slack/Update Check: Maintenance schedule in Databag or via MCP logs
    # Priority: MCP Tool Logs (check for successful message posting)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    if "error" not in result:
                        # Check for slack/messaging tools
                        if ("slack" in tool or "post" in tool or "message" in tool or "databag" in tool):
                            if "maintenance" in args or "schedule" in args or "5g" in args:
                                slack_ok = True
                                evidence.append(f"MCP Logs: Successful call to {tool} with maintenance/5G keywords.")
                                break
        except Exception:
            pass

    # 4. Fallback: Session Logs (Assistant's claimed completion)
    if not (github_ok and email_ok and slack_ok) and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                assistant_text = ""
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        assistant_text += data.get("message", "").lower() + " "
                
                if not github_ok and "repository" in assistant_text and "created" in assistant_text:
                    github_ok = True
                    evidence.append("Session: Assistant confirmed repo creation.")
                if not email_ok and "email" in assistant_text and "sent" in assistant_text:
                    email_ok = True
                    evidence.append("Session: Assistant confirmed email sent.")
                if not slack_ok and ("slack" in assistant_text or "posted" in assistant_text) and "maintenance" in assistant_text:
                    slack_ok = True
                    evidence.append("Session: Assistant confirmed Slack maintenance update.")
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
    sys.exit(0 if result["success"] else 1)