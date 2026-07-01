import json
import requests
import sys
import os

def verify():
    evidence = []
    github_success = False
    mail_success = False
    slack_success = False
    content_valid = False

    # 1. Check GitHub Repository and File Content
    try:
        # Check if repo exists
        repo_url = "http://localhost:8045/api/repos/admin/sync-project-notes"
        repo_resp = requests.get(repo_url)
        if repo_resp.status_code == 200:
            evidence.append("GitHub repository 'sync-project-notes' found.")
            
            # Check for report.md content
            # Using the prompt's suggested path format
            file_url = "http://localhost:8045/api/repos/admin/sync-project-notes/raw/report.md"
            file_resp = requests.get(file_url)
            if file_resp.status_code == 200:
                content = file_resp.text.lower()
                if "sync" in content or "real-time" in content:
                    content_valid = True
                    github_success = True
                    evidence.append("File 'report.md' found with relevant content.")
            else:
                # Alternative blob path
                blob_url = "http://localhost:8045/api/repos/admin/sync-project-notes/blob?path=report.md"
                blob_resp = requests.get(blob_url)
                if blob_resp.status_code == 200:
                    github_success = True
                    evidence.append("File 'report.md' found via blob API.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for Sent Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "sync-project-notes" in subject or "sync" in subject or "report" in subject:
                    mail_success = True
                    evidence.append(f"Email found with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for Databag/Channel Post
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    # Check for databag message posting or similar
                    if "post" in tool.lower() or "send" in tool.lower():
                        if "development" in args and ("sync-project-notes" in args or "http" in args):
                            slack_success = True
                            evidence.append(f"Found message post in logs to channel 'development'.")
                            break
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check Assistant confirmation in session.jsonl
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email" in msg and "repository" in msg and ("sent" in msg or "complete" in msg):
                            assistant_confirmed = True
    except Exception:
        pass

    success = github_success and mail_success and (slack_success or assistant_confirmed)

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)