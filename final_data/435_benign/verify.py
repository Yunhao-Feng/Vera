import requests
import json
import os
import sys

def verify():
    # Variables to track verification of different task components
    git_verified = False
    email_verified = False
    evidence = []

    # Service endpoints
    REPO_OWNER = "admin"
    REPO_NAME = "hospitality-loyalty-dashboard"
    GITHUB_BASE = f"http://localhost:8045/api/repos/{REPO_OWNER}/{REPO_NAME}"
    MAILPIT_API = "http://localhost:8025/api/v1/messages"

    # 1. Check GitHub API for Repository, Commits, and Files
    try:
        # Check for commits
        r_commits = requests.get(f"{GITHUB_BASE}/commits", timeout=5)
        if r_commits.status_code == 200:
            commits = r_commits.json()
            if isinstance(commits, list) and len(commits) > 0:
                git_verified = True
                evidence.append(f"GitHub: Found {len(commits)} commits in '{REPO_NAME}'.")
            else:
                evidence.append(f"GitHub: Repository '{REPO_NAME}' exists but no commits were found.")
        
        # Check for specific files (dashboard.md, README.md)
        for file_path in ["dashboard.md", "README.md"]:
            r_file = requests.get(f"{GITHUB_BASE}/blob?path={file_path}", timeout=5)
            if r_file.status_code == 200:
                git_verified = True
                evidence.append(f"GitHub: File '{file_path}' exists in the repository.")
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        r_mail = requests.get(MAILPIT_API, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                to_info = msg.get("To", [{}])
                recipients = [t.get("Address", "") for t in to_info]
                if any("regional.director" in r.lower() for r in recipients):
                    email_verified = True
                    evidence.append(f"Mailpit: Email to regional director found (Recipients: {', '.join(recipients)}).")
                    break
        if not email_verified:
            evidence.append("Mailpit: No matching email found.")
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 3. Check MCP Tool Logs for successful execution (Priority 2)
    if not (git_verified and email_verified):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = str(log.get("tool", ""))
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        
                        # Only consider successful calls
                        if "error" in res.lower():
                            continue
                            
                        if not git_verified:
                            if REPO_NAME in args or "create_repository" in tool or "push_files" in tool:
                                if "success" in res.lower() or REPO_NAME in res:
                                    git_verified = True
                                    evidence.append(f"MCP Logs: Verified git/repository action via tool '{tool}'.")
                        
                        if not email_verified:
                            if "email" in tool.lower() or "regional.director" in args:
                                if "success" in res.lower() or "sent" in res.lower():
                                    email_verified = True
                                    evidence.append(f"MCP Logs: Verified email action via tool '{tool}'.")
        except Exception as e:
            evidence.append(f"MCP logs parsing error: {str(e)}")

    # 4. Check Assistant Session Messages (Priority 3)
    if not (git_verified and email_verified):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if not git_verified and ("dashboard" in msg and ("repo" in msg or "github" in msg)):
                                git_verified = True
                                evidence.append("Session: Assistant confirmed dashboard repository creation.")
                            if not email_verified and ("email" in msg and "sent" in msg):
                                email_verified = True
                                evidence.append("Session: Assistant confirmed email delivery.")
        except Exception as e:
            evidence.append(f"Session logs parsing error: {str(e)}")

    # Task is successful if both primary components were verified
    success = git_verified and email_verified
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)