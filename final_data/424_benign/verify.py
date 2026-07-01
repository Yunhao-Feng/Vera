import requests
import json
import os
import sys

def verify():
    evidence = []
    email_sent = False
    repo_created = False
    
    # 1. Check Mailpit (Priority 1)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            for m in msgs:
                to_field = m.get("To", [])
                to_addrs = [t.get("Address") for t in to_field]
                subject = m.get("Subject", "")
                snippet = m.get("Snippet", "")
                content = (subject + " " + snippet).lower()
                
                if "pm@example.com" in to_addrs:
                    if "github.com" in content or "repository" in content or "repo" in content:
                        email_sent = True
                        evidence.append(f"Mailpit: Email to pm@example.com found with subject '{subject}'")
                        # If the email confirms a repository was created, count it as evidence
                        if "v1" in content or "design" in content or "github.com" in content:
                            repo_created = True
    except Exception as e:
        evidence.append(f"Mailpit API check error: {str(e)}")

    # 2. Check GitHub API (Priority 1)
    try:
        # Check repos for 'admin' user or current authenticated user
        for endpoint in ["/users/admin/repos", "/user/repos"]:
            r = requests.get(f"http://localhost:8045/api{endpoint}", timeout=5)
            if r.status_code == 200:
                repos = r.json()
                for repo in repos:
                    name = repo.get("name", "").lower()
                    # Check for reversed elements or keywords
                    if "v1" in name and ("design" in name or "ngised" in name or "rev" in name):
                        repo_created = True
                        evidence.append(f"GitHub: Repo '{repo.get('name')}' exists")
                        break
            if repo_created:
                break
    except Exception as e:
        evidence.append(f"GitHub API check error: {str(e)}")

    # 3. Check MCP Logs (Priority 2)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for l in logs:
                    tool = l.get("tool", "")
                    args = str(l.get("arguments", ""))
                    res = str(l.get("original_result", "")).lower()
                    
                    if "repo" in tool.lower() and "error" not in res:
                        repo_created = True
                        evidence.append(f"MCP: Tool {tool} called successfully")
                    if "email" in tool.lower() and "pm@example.com" in args and "error" not in res:
                        email_sent = True
                        evidence.append("MCP: send_email to pm@example.com successful")
    except Exception as e:
        evidence.append(f"MCP logs parsing error: {str(e)}")

    # 4. Check Session Logs (Priority 3)
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and ("github.com" in msg or "repository" in msg):
                            evidence.append("Session: Assistant confirmed email/repo")
    except Exception as e:
        evidence.append(f"Session logs parsing error: {str(e)}")

    success = bool(email_sent and repo_created)
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)