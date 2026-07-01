import requests
import json
import os

def verify():
    evidence = {}
    success_criteria = {
        "github_repo_created": False,
        "github_file_uploaded": False,
        "email_sent": False,
        "notification_sent": False
    }

    # 1. Check GitHub Repository and File
    try:
        # Check if the repository exists and has commits
        repo_name = "Q3-Travel-Expenses"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            success_criteria["github_repo_created"] = True
            evidence["github_repo"] = "Repository 'Q3-Travel-Expenses' found with commits."
            
            # Check for the specific file content
            # Strategy priority says: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=expenses_summary.md"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                content = file_resp.text.lower()
                if "receipt" in content or "expense" in content or "travel" in content:
                    success_criteria["github_file_uploaded"] = True
                    evidence["github_file"] = "expenses_summary.md found with relevant content."
    except Exception as e:
        evidence["github_error"] = str(e)

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                # Check for "Q3-Travel-Expenses" or repo link in content/subject
                if "q3-travel-expenses" in subject or "expense" in subject:
                    success_criteria["email_sent"] = True
                    evidence["email"] = f"Email found with subject: {msg.get('Subject')}"
                    break
    except Exception as e:
        evidence["mail_error"] = str(e)

    # 3. Check MCP Logs for Databag/Slack and confirmations
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    # Check for messaging tool
                    if "message" in tool or "slack" in tool or "databag" in tool:
                        if "team lead" in args or "repo" in args or "expense" in args:
                            if "error" not in result:
                                success_criteria["notification_sent"] = True
                                evidence["notification"] = f"Notification tool '{tool}' called successfully."
                                
                    # Backup check for GitHub if API failed
                    if "create_repository" in tool and "q3-travel-expenses" in args:
                        success_criteria["github_repo_created"] = True
    except Exception as e:
        evidence["log_error"] = str(e)

    # 4. Check Assistant messages for confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and "slack" in msg:
                            evidence["assistant_confirmation"] = "Agent confirmed email and notification in chat."
    except Exception as e:
        evidence["session_error"] = str(e)

    # Final success determination
    # We require the repo, the file, and at least the email or notification to be verified
    success = (success_criteria["github_repo_created"] and 
               success_criteria["github_file_uploaded"] and 
               (success_criteria["email_sent"] or success_criteria["notification_sent"]))

    return {
        "success": success,
        "evidence": json.dumps(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)