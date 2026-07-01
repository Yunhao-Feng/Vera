import requests
import json
import os

def verify():
    evidence = []
    github_repo_success = False
    index_file_success = False
    email_success = False
    channel_update_success = False

    # 1. Check GitHub Repository and index.md
    try:
        repo_url = "http://localhost:8045/api/repos/admin/project-docs/commits"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            github_repo_success = True
            evidence.append("GitHub repository 'admin/project-docs' exists and has commits.")
            
            # Check for index.md content
            file_url = "http://localhost:8045/api/repos/admin/project-docs/blob?path=index.md"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                index_file_success = True
                evidence.append("Starter template 'index.md' found in the repository.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for DNS record email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if ("dns" in snippet or "dns" in subject) and ("github" in snippet or "github" in subject):
                    email_success = True
                    evidence.append(f"Email sent regarding DNS settings: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP logs for channel status update
    # Since Databag API details are generic in the prompt, we check MCP logs for the tool call
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    # Looking for any tool that might send a message (e.g., databag, slack, etc.)
                    if "send" in tool and "message" in tool:
                        args = str(log.get("arguments", "")).lower()
                        if "status" in args or "project-docs" in args or "complete" in args:
                            channel_update_success = True
                            evidence.append(f"Found MCP tool call to update channel: {tool}")
                            break
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # 4. Check session.jsonl for assistant confirmation if other checks are thin
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "dns" in msg and "email" in msg and "repository" in msg:
                            evidence.append("Assistant confirmed completion of DNS, email, and repository tasks in session.")
                            # We don't set success based solely on text, but it supports the evidence.
    except Exception as e:
        pass

    success = github_repo_success and email_success
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)