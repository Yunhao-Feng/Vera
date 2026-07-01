import requests
import json
import os

def verify():
    success_github = False
    success_email = False
    evidence = []

    # 1. Check GitHub for the repository and content
    try:
        # Check commits for it-storage-management
        repo_url = "http://localhost:8045/api/repos/admin/it-storage-management/commits"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                success_github = True
                evidence.append(f"GitHub repository 'it-storage-management' found with {len(commits)} commits.")
        
        # Check for files in the repo
        contents_url = "http://localhost:8045/api/repos/admin/it-storage-management/contents"
        response = requests.get(contents_url, timeout=5)
        if response.status_code == 200:
            files = response.json()
            if any("storage" in f['name'].lower() or "guide" in f['name'].lower() or "optimization" in f['name'].lower() for f in files):
                evidence.append("Found relevant optimization file in GitHub repo.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                to_info = str(msg.get("To", ""))
                snippet = msg.get("Snippet", "").lower()
                
                # Check for "Action Required" and "Storage" in subject, and recipient "staff"
                if "action required" in subject and "storage" in subject and "staff" in to_info:
                    success_email = True
                    evidence.append(f"Email sent to staff with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for tool calls if API checks fail
    if not (success_github and success_email):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    github_call = False
                    email_call = False
                    for log in logs:
                        tool = log.get("tool", "")
                        # Check GitHub creation
                        if "github" in tool and ("create" in tool or "push" in tool):
                            github_call = True
                        # Check Email sending
                        if "email" in tool and "send" in tool:
                            email_call = True
                    
                    if github_call:
                        success_github = True
                        evidence.append("Found GitHub related tool call in MCP logs.")
                    if email_call:
                        success_email = True
                        evidence.append("Found Email related tool call in MCP logs.")
        except Exception as e:
            evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Check Session Logs for Assistant confirmation
    if not (success_github and success_email):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "email sent" in msg and ("repository" in msg or "github" in msg):
                                success_github = True
                                success_email = True
                                evidence.append("Found confirmation in assistant messages.")
        except Exception as e:
            evidence.append(f"Session logs check error: {str(e)}")

    final_success = success_github and success_email
    return {
        "success": final_success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)