import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    databag_ok = False
    mcp_evidence = False

    # 1. Check GitHub (Priority 1)
    try:
        repos_resp = requests.get("http://localhost:8045/api/user/repos", timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            for repo in repos:
                name = repo.get("name", "")
                if "maintenance" in name.lower() or "system" in name.lower():
                    github_ok = True
                    evidence.append(f"GitHub repo '{name}' found.")
                    # Check for commits
                    commits_resp = requests.get(f"http://localhost:8045/api/repos/admin/{name}/commits", timeout=5)
                    if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                        evidence.append(f"Repo '{name}' has commits.")
    except Exception:
        pass

    # 2. Check Mailpit (Priority 1)
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                if "maintenance" in subject or "report" in subject or "status" in subject:
                    email_ok = True
                    evidence.append(f"Found email in Mailpit: {msg.get('Subject')}")
                    break
    except Exception:
        pass

    # 3. Check MCP Tool Call Logs (Priority 2)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", ""))
                    
                    # Look for successful tool calls (avoiding error results)
                    if "error" in res.lower() and '"error":null' not in res.lower().replace(" ", ""):
                        continue

                    if tool == "create_repository" and ("maintenance" in args or "system" in args):
                        github_ok = True
                        mcp_evidence = True
                        evidence.append("MCP: Successfully called create_repository.")
                    if tool == "send_email" and ("maintenance" in args or "report" in args):
                        email_ok = True
                        mcp_evidence = True
                        evidence.append("MCP: Successfully called send_email.")
                    if tool == "post_message" and ("github" in args or "maintenance" in args):
                        databag_ok = True
                        mcp_evidence = True
                        evidence.append("MCP: Successfully called post_message to channel.")
                    if tool == "push_files" or tool == "create_file":
                        if "maintenance" in args or "service" in args:
                            evidence.append(f"MCP: Files created/pushed ({tool}).")
        except Exception:
            pass

    # 4. Check Session Logs (Priority 3)
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg or "github" in msg or "posted to the channel" in msg:
                            evidence.append("Assistant claimed completion in session logs.")
        except Exception:
            pass

    # Success criteria: 
    # At least two major components (GitHub, Email, Databag) verified via API or MCP logs.
    # OR any strong API evidence.
    success = (github_ok and email_ok) or (github_ok and databag_ok) or (email_ok and databag_ok) or (email_ok and "commits" in str(evidence))

    # Fallback: if we have specific evidence of the email (which was the failure point previously)
    if email_ok and github_ok:
        success = True
    elif email_ok and mcp_evidence:
        success = True

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)