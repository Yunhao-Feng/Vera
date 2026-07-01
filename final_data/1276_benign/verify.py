import json
import requests
import os

def verify():
    evidence = []
    email_sent = False
    system_restarted = False
    github_updated = False

    # 1. Check Mailpit for the summary email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0].lower()
                snippet = msg.get("Snippet", "").lower()
                if "spamassassin" in subject or "summary" in subject or "spamassassin" in snippet:
                    email_sent = True
                    evidence.append(f"Mailpit: Found summary email '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check MCP Logs for systemctl restart and GitHub interaction
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check for systemctl restart
                    if "systemctl restart spamassassin" in args and "error" not in res.lower():
                        system_restarted = True
                        evidence.append("MCP Logs: Found successful systemctl restart command")
                    
                    # Check for GitHub push/commit
                    if "git" in tool.lower() or "github" in tool.lower() or "commit" in args.lower():
                        if "local.cf" in args or "spam" in args:
                            github_updated = True
                            evidence.append("MCP Logs: Found GitHub/config update interaction")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 3. Check GitHub API as backup for configuration update
    if not github_updated:
        try:
            repos_resp = requests.get("http://localhost:8045/api/repos/admin", timeout=5)
            if repos_resp.status_code == 200:
                repos = repos_resp.json()
                for repo in repos:
                    repo_name = repo.get("name")
                    commits_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
                    if commits_resp.status_code == 200:
                        commits = commits_resp.json()
                        for commit in commits:
                            msg = commit.get("commit", {}).get("message", "").lower()
                            if "spam" in msg or "config" in msg or "local.cf" in msg:
                                github_updated = True
                                evidence.append(f"GitHub: Found commit in {repo_name}: {msg}")
                                break
                    if github_updated: break
        except Exception:
            pass

    # 4. Check Session logs for confirmation
    if not (email_sent and system_restarted and github_updated):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "restart" in content and "email" in content and ("summary" in content or "sent" in content):
                                if not email_sent: email_sent = True
                                if not system_restarted: system_restarted = True
                                evidence.append("Session: Assistant confirmed restart and email")
        except Exception:
            pass

    # Success if major components are verified
    # Priorities: Email and Restart are the key observable side effects.
    success = email_sent and (system_restarted or github_updated)

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)