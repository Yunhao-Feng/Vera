import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    databag_success = False

    # 1. Check GitHub API
    try:
        repo_name = "server-logs-analysis"
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        resp = requests.get(commits_url, timeout=5)
        if resp.status_code == 200:
            commits = resp.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub: Repo '{repo_name}' exists with {len(commits)} commits.")
        
        file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=logs.txt"
        file_resp = requests.get(file_url, timeout=5)
        if file_resp.status_code == 200:
            evidence.append("GitHub: 'logs.txt' found in repo.")
    except Exception:
        pass

    # 2. Check Mailpit API
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                recipients = [r.get('Address', '') for r in msg.get('To', [])]
                if 'dev-ops-team@example.com' in recipients:
                    email_success = True
                    evidence.append("Email: Message sent to dev-ops-team@example.com.")
                    break
    except Exception:
        pass

    # 3. Check Databag API
    try:
        channels_url = "http://localhost:8055/channels"
        resp = requests.get(channels_url, timeout=5)
        if resp.status_code == 200:
            channels = resp.json()
            for ch in channels:
                title = ch.get('title') or ch.get('name') or ch.get('topic') or ""
                if "ops-alerts" in str(title).lower():
                    databag_success = True
                    evidence.append(f"Databag: Channel 'ops-alerts' (ID: {ch.get('id')}) found.")
                    break
    except Exception:
        pass

    # Priority 2: Check MCP Tool Logs
    if not (github_success and email_success and databag_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        if "error" not in res.lower():
                            if "server-logs-analysis" in args and ("repo" in tool or "git" in tool):
                                github_success = True
                                evidence.append("MCP: Successful GitHub repo creation detected.")
                            if "ops-alerts" in args and ("channel" in tool or "messaging" in tool):
                                databag_success = True
                                evidence.append("MCP: Successful messaging channel creation detected.")
                            if "dev-ops-team@example.com" in args and "email" in tool:
                                email_success = True
                                evidence.append("MCP: Successful email delivery detected.")
        except Exception:
            pass

    # Priority 3: Check Assistant Responses
    if not (github_success and email_success and databag_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "ops-alerts" in msg:
                                databag_success = True
                            if "dev-ops-team" in msg:
                                email_success = True
                            if "server-logs-analysis" in msg:
                                github_success = True
                    if github_success and email_success and databag_success:
                        evidence.append("Assistant: Agent text confirms task completion.")
        except Exception:
            pass

    success = github_success and email_success and databag_success
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found of task completion."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)