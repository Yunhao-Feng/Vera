import requests
import json
import os

def verify():
    success_git = False
    success_email = False
    evidence = []

    # 1. Check GitHub for the proposal documentation
    try:
        # Based on turn history, the repo is admin/infrastructure-expansion
        repo_path = "admin/infrastructure-expansion"
        commits_url = f"http://localhost:8045/api/repos/{repo_path}/commits"
        r_git = requests.get(commits_url, timeout=5)
        if r_git.status_code == 200:
            commits = r_git.json()
            if commits and len(commits) > 0:
                success_git = True
                evidence.append(f"GitHub: Found {len(commits)} commits in {repo_path}.")
            
        # Also check for files if commits aren't definitive
        files_url = f"http://localhost:8045/api/repos/{repo_path}/contents"
        r_files = requests.get(files_url, timeout=5)
        if r_files.status_code == 200:
            files = r_files.json()
            if any("proposal" in f.get("name", "").lower() or "base_station" in f.get("name", "").lower() for f in files):
                success_git = True
                evidence.append(f"GitHub: Found proposal related file in {repo_path}.")
    except Exception as e:
        evidence.append(f"GitHub API check error: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mail_url, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for keywords related to the task
                if ("proposal" in subject or "deployment" in subject or "base station" in subject or 
                    "proposal" in snippet or "infrastructure" in snippet):
                    success_email = True
                    evidence.append(f"Mailpit: Found email with subject '{msg.get('Subject')}' sent to {msg.get('To')}.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check error: {str(e)}")

    # 3. Fallback: Check MCP logs for tool execution
    if not (success_git and success_email):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", "")).lower()
                        res = str(log.get("original_result", "")).lower()
                        
                        # Check for github activity
                        if ("github" in tool or "create" in tool) and "infrastructure" in args and "error" not in res:
                            success_git = True
                        # Check for email activity
                        if "send_email" in tool and "proposal" in args and "error" not in res:
                            success_email = True
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    # Final determination
    is_success = success_git and success_email
    
    return {
        "success": is_success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)