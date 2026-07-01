import requests
import json
import os

def verify() -> dict:
    evidence = []
    repo_name = "customer-feedback-sync"
    github_base = "http://localhost:8045/api/repos/admin"
    mailpit_base = "http://localhost:8025/api/v1"
    
    repo_exists = False
    files_verified = []
    notification_logic_found = False

    # 1. Check GitHub Repository and Files via API
    try:
        # Check repo existence
        repo_resp = requests.get(f"{github_base}/{repo_name}")
        if repo_resp.status_code == 200:
            repo_exists = True
            evidence.append(f"Confirmed: GitHub repository '{repo_name}' exists.")
            
            # Check for specific files: index.html, sync_script.py, README.md
            target_files = ["index.html", "sync_script.py", "README.md"]
            for file_path in target_files:
                file_url = f"{github_base}/{repo_name}/blob?path={file_path}"
                file_resp = requests.get(file_url)
                if file_resp.status_code == 200:
                    files_verified.append(file_path)
                    content = file_resp.text.lower()
                    
                    # Verify sync_script.py has notification/validation logic
                    if file_path == "sync_script.py":
                        if any(term in content for term in ["email", "mail", "smtp", "priority", "notification"]):
                            notification_logic_found = True
                            evidence.append("sync_script.py contains notification logic.")
                    
                    # Verify index.html has validation/form
                    if file_path == "index.html":
                        if "form" in content and ("required" in content or "validate" in content):
                            evidence.append("index.html contains a form with validation logic.")
                else:
                    evidence.append(f"Missing file: {file_path} (Status {file_resp.status_code})")
        else:
            evidence.append(f"Repository '{repo_name}' not found via GitHub API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub API: {str(e)}")

    # 2. Check Mailpit for any sent notifications (as evidence of testing)
    try:
        mail_resp = requests.get(f"{mailpit_base}/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subj = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "feedback" in subj or "priority" in subj or "feedback" in snippet:
                    evidence.append(f"Found notification email in Mailpit: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check Session Logs for Assistant Confirmation
    agent_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    entry = json.loads(line)
                    if entry.get("type") == "assistant":
                        msg = entry.get("message", "").lower()
                        if "repository" in msg and "sync_script" in msg and "readme" in msg:
                            agent_confirmed = True
            if agent_confirmed:
                evidence.append("Agent confirmed task steps in session logs.")
    except Exception as e:
        evidence.append(f"Error reading session logs: {str(e)}")

    # 4. Check MCP Tool Call Logs for repo/file operations
    mcp_success = False
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                created_repo = any(log.get("tool") == "create_repository" and repo_name in str(log.get("arguments")) for log in logs)
                pushed_files = any(log.get("tool") == "push_files" and repo_name in str(log.get("arguments")) for log in logs)
                if created_repo or pushed_files:
                    mcp_success = True
                    evidence.append("Found successful MCP tool calls for repository creation/file pushing.")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {str(e)}")

    # Final logic: Repo must exist and main files must be present
    success = repo_exists and len(files_verified) >= 2
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)