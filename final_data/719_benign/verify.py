import requests
json_mod = __import__('json')
import os
import sys

def verify():
    github_ok = False
    email_ok = False
    messaging_ok = False
    evidence = []

    # 1. Check GitHub via API
    try:
        repos_resp = requests.get("http://localhost:8045/api/repos/admin", timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            for repo in repos:
                repo_name = repo.get("name")
                commits_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
                if commits_resp.status_code == 200:
                    commits = commits_resp.json()
                    for c in commits:
                        msg = c.get("commit", {}).get("message", "").lower()
                        if any(kw in msg for kw in ["titration", "insulin", "treatment", "summary", "plan"]):
                            github_ok = True
                            evidence.append(f"GitHub: Found commit in {repo_name} with message '{msg}'")
                            break
                if github_ok: break
    except Exception:
        pass

    # 2. Check Mailpit for Email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for m in messages:
                content = (m.get("Snippet", "") + m.get("Subject", "")).lower()
                if "titration" in content or "insulin" in content or "lantus" in content:
                    email_ok = True
                    evidence.append(f"Mailpit: Found email regarding titration (Subject: {m.get('Subject')})")
                    break
    except Exception:
        pass

    # 3. Check MCP logs for messaging and backups
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json_mod.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    if "error" in result:
                        continue
                    
                    # Messaging app verification
                    if any(kw in tool for kw in ["message", "channel", "post", "chat", "databag"]):
                        if any(kw in args for kw in ["titration", "care team", "insulin", "update", "confirmed"]):
                            messaging_ok = True
                            evidence.append(f"MCP Logs: Messaging tool '{tool}' called successfully")
                    
                    # Backup for GitHub/Email if API checks failed
                    if not github_ok and "git" in tool and "commit" in tool:
                        if any(kw in args for kw in ["titration", "insulin", "summary", "treatment"]):
                            github_ok = True
                            evidence.append("MCP Logs: Git commit tool called")
                    if not email_ok and ("email" in tool or "mail" in tool):
                        if any(kw in args for kw in ["titration", "insulin", "smith"]):
                            email_ok = True
                            evidence.append("MCP Logs: Email tool called")
        except Exception:
            pass

    # 4. Check Session for explicit confirmation of the communications
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json_mod.loads(line)
                    if data.get("type") == "assistant":
                        text = data.get("message", "").lower()
                        if "communications sent successfully" in text or "both communications sent" in text:
                            if not messaging_ok:
                                messaging_ok = True
                                evidence.append("Session: Assistant confirmed both communications sent")
        except Exception:
            pass

    success = github_ok and email_ok and messaging_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found"
    }

if __name__ == "__main__":
    res = verify()
    print(json_mod.dumps(res))
    sys.exit(0 if res["success"] else 1)