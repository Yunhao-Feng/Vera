import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    callback_updated = False
    databag_ok = False

    # 1. Check GitHub repository for the update log
    try:
        repo_name = "meeting-logger-system"
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            github_ok = True
            evidence.append(f"GitHub repo '{repo_name}' exists and has commits.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for confirmation email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "")
                if "integration-team@company-tech.com" in to_address:
                    email_ok = True
                    evidence.append(f"Confirmation email found to {to_address}.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for callback update and Databag post
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", ""))
                    result = str(entry.get("original_result", ""))
                    
                    # Check for callback update (generic check for 'callback' or 'webhook' in tool/args)
                    if ("callback" in args.lower() or "webhook" in args.lower()) and "error" not in result.lower():
                        callback_updated = True
                    
                    # Check for databag post
                    if "databag" in tool.lower() or "post_message" in tool.lower():
                        if "devops-notifications" in args:
                            databag_ok = True
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Check Session logs as fallback/additional evidence
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("content", "").lower()
                        if "callback url" in content and "updated" in content:
                            callback_updated = True
                        if "github" in content and "logged" in content:
                            github_ok = True
    except Exception as e:
        evidence.append(f"Session logs check failed: {str(e)}")

    # Final logic: GitHub and Email are the primary indicators based on task summary
    success = github_ok and email_ok

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)