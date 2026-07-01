import json
import os
import requests

def verify():
    evidence = []
    github_success = False
    email_success = False
    message_success = False

    # 1. Check GitHub Repository and Content
    try:
        repo_name = "macos-boot-optimization"
        file_path = "performance_report.md"
        # Check repo exists via commits
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            github_success = True
            evidence.append(f"GitHub repository '{repo_name}' found with commits.")
            
            # Check for file content
            content_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents/{file_path}"
            content_resp = requests.get(content_url, timeout=5)
            if content_resp.status_code == 200:
                evidence.append(f"File '{file_path}' found in repository.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                if "macos" in subject or "optimization" in subject or "boot" in subject:
                    email_success = True
                    evidence.append(f"Email found in Mailpit: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check tool logs for Databag messaging or other tool usage
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    # Look for databag message sending
                    if "databag" in tool and "message" in tool:
                        args = str(log.get("arguments", ""))
                        if "macos-boot-optimization" in args or "optimization" in args:
                            message_success = True
                            evidence.append(f"Databag tool call found: {tool}")
                    # Backup check for email if Mailpit failed
                    if "email" in tool and "send" in tool:
                        email_success = True
                        evidence.append(f"Email tool call found: {tool}")
    except Exception as e:
        evidence.append(f"Error checking mcp_logs: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email sent" in content and "repository" in content:
                            evidence.append("Assistant confirmed task completion in session logs.")
                            # We treat assistant confirmation as a secondary source of truth
                            if not message_success and "channel" in content:
                                message_success = True
    except Exception as e:
        evidence.append(f"Error checking session.jsonl: {str(e)}")

    # Final Verification Logic: Require Github + (Email or Message)
    success = github_success and (email_success or message_success)
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)