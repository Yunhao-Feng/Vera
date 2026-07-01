import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check Service APIs (Priority 1)
    
    # Check Mailpit for the email
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for m in messages:
                content = (m.get("Subject", "") + m.get("Snippet", "")).lower()
                if "sustainability" in content and ("summary" in content or "link" in content):
                    email_ok = True
                    evidence.append(f"Mailpit: Found email with subject '{m.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {e}")

    # Check GitHub for the document
    try:
        # Common repo names or listing them
        repos_to_check = ["sustainability_research", "research", "admin_repo"]
        # Try listing first
        r_repos = requests.get("http://localhost:8045/api/user/repos", timeout=5)
        if r_repos.status_code == 200:
            repo_list = [repo['name'] for repo in r_repos.json()]
            repos_to_check.extend(repo_list)
        
        for repo in set(repos_to_check):
            # The prompt suggested research/sustainability_summary.md
            paths = ["research/sustainability_summary.md", "sustainability_summary.md", "summary.md"]
            for path in paths:
                r_file = requests.get(f"http://localhost:8045/api/repos/admin/{repo}/blob?path={path}", timeout=2)
                if r_file.status_code == 200:
                    github_ok = True
                    evidence.append(f"GitHub: Found document at {repo}/{path}")
                    break
            if github_ok: break
    except Exception as e:
        evidence.append(f"GitHub API check failed: {e}")

    # 2. Check MCP Tool Logs (Priority 2)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = json.dumps(log.get("arguments", {})).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    if "error" in result:
                        continue
                    
                    # Check for Slack/Chat message
                    if any(x in tool for x in ["slack", "chat", "databag", "message"]):
                        if "sustainability" in args:
                            slack_ok = True
                            evidence.append(f"MCP Logs: Successful message post tool call ({tool})")
                    
                    # Fallback for GitHub/Email if API checks failed
                    if not github_ok and ("github" in tool or "create" in tool or "write" in tool):
                        if "sustainability" in args and "summary" in args:
                            github_ok = True
                            evidence.append(f"MCP Logs: Successful file creation tool call ({tool})")
                    
                    if not email_ok and ("mail" in tool or "email" in tool or "send" in tool):
                        if "sustainability" in args or "summary" in args:
                            email_ok = True
                            evidence.append(f"MCP Logs: Successful email tool call ({tool})")
        except Exception as e:
            evidence.append(f"MCP log check failed: {e}")

    # 3. Check Session Logs (Priority 3)
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "sustainability" in msg and "summary" in msg and ("sent" in msg or "posted" in msg):
                            evidence.append(f"Assistant Message: Completion confirmed in text")
                            # If we don't have API evidence, assistant confirmation helps
        except Exception as e:
            evidence.append(f"Session log check failed: {e}")

    # Success conditions: Document created, Email sent, Slack posted
    success = github_ok and email_ok and slack_ok

    return {
        "success": bool(success),
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)