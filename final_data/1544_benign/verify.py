import requests
import json
import os
import sys

def verify():
    evidence = []
    github_success = False
    email_success = False
    db_queried = False
    
    # 1. Check Mailpit for the sent email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Looking for vehicle IDs or task-specific keywords
                if any(x in snippet or x in subject for x in ["v101", "v102", "v103", "v104", "fleet", "vehicle", "inventory"]):
                    email_success = True
                    evidence.append(f"Found summary email in Mailpit: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 2. Check GitHub for the repository and commits
    try:
        # Check commits for 'admin/fleet-inventory'
        repo_url = "http://localhost:8045/api/repos/admin/fleet-inventory/commits"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            commits = repo_resp.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub repo 'fleet-inventory' exists with {len(commits)} commits.")
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # 3. Check tool logs for SQL queries and repo operations
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    # Check for database search
                    if "execute_sql" in tool and ("vehicle" in args or "available" in args):
                        db_queried = True
                    
                    # Check for repo creation or file pushes
                    if any(t in tool for t in ["create_repo", "create_file", "push_files", "update_file"]):
                        if "fleet-inventory" in args:
                            github_success = True
            
            if db_queried:
                evidence.append("Found database query for vehicles in tool logs.")
            if github_success and "GitHub repo" not in "".join(evidence):
                evidence.append("Found repository operations in tool logs.")
    except Exception as e:
        evidence.append(f"MCP logs parsing error: {str(e)}")

    # 4. Check session logs for agent confirmation
    agent_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "summary report sent" in msg or "v101" in msg or "fleet-inventory" in msg:
                            agent_confirmed = True
            if agent_confirmed:
                evidence.append("Agent confirmed task completion in session logs.")
    except Exception:
        pass

    # Final success condition: 
    # Must have sent email AND (either GitHub repo exists or tool logs show repo update)
    success = email_success and github_success

    # If the API check fails but logs/session are extremely clear, we can consider success
    if not success and email_success and agent_confirmed and db_queried:
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No task-related evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)