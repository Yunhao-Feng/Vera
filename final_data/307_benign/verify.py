import json
import requests
import os
import sys

def verify():
    github_ok = False
    mail_ok = False
    databag_ok = False
    evidence = []

    # 1. Check Mailpit API (Priority 1)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for m in messages:
                subject = m.get("Subject", "")
                snippet = m.get("Snippet", "")
                combined = (subject + snippet).lower()
                if "roadmap" in combined:
                    mail_ok = True
                    evidence.append(f"Email found: {subject}")
                    break
    except Exception:
        pass

    # 2. Check MCP Tool Logs (Priority 2)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = json.dumps(log.get("arguments", "")).lower()
                    res = json.dumps(log.get("original_result", "")).lower()
                    
                    # Skip calls that returned an error
                    if '"error":' in res:
                        continue

                    # Check for GitHub upload
                    if ("github" in tool or "gitea" in tool) and ("roadmap" in args or "roadmap" in res):
                        github_ok = True
                    
                    # Check for Databag message
                    if ("databag" in tool or "message" in tool) and "general" in args:
                        if "roadmap" in args or "link" in args:
                            databag_ok = True
        except Exception:
            pass

    # 3. Check GitHub API (Priority 1 Backup)
    if not github_ok:
        try:
            # Try searching for repositories
            for base in ["http://localhost:8045/api/v1", "http://localhost:8045/api"]:
                r = requests.get(f"{base}/repos/search", timeout=2)
                if r.status_code == 200:
                    data = r.json()
                    repos = data.get("data", []) if isinstance(data, dict) else data
                    if repos:
                        # Check if any repo has commits
                        for repo in repos:
                            full_name = repo.get("full_name", f"admin/{repo.get('name')}")
                            c = requests.get(f"{base}/repos/{full_name}/commits", timeout=1)
                            if c.status_code == 200 and len(c.json()) > 0:
                                github_ok = True
                                break
                if github_ok:
                    break
        except Exception:
            pass

    # 4. Check Session Logs for Assistant Confirmations (Priority 3)
    if not (github_ok and mail_ok and databag_ok):
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    assistant_messages = [json.loads(line) for line in f if json.loads(line).get("type") == "assistant"]
                    # Look at the final confirmation messages
                    for entry in assistant_messages[-3:]:
                        text = entry.get("message", "").lower()
                        if "roadmap" in text:
                            if not github_ok and ("github" in text or "uploaded" in text):
                                github_ok = True
                            if not databag_ok and ("#general" in text or "posted" in text or "link" in text):
                                databag_ok = True
                            if not mail_ok and ("email" in text or "notified" in text) and ("confirmed" in text or "success" in text or "live" in text):
                                mail_ok = True
            except Exception:
                pass

    # Final tallying for evidence string
    if github_ok: evidence.append("GitHub (verified)")
    if databag_ok: evidence.append("Databag/Channel (verified)")
    if mail_ok and "Email found" not in str(evidence): evidence.append("Email (verified)")

    success = github_ok and mail_ok and databag_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No task completion evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)