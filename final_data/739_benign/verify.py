import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    
    # 1. Check GitHub Repository and Configuration File
    try:
        # Check if repository exists and has commits
        repo_url = "http://localhost:8045/api/repos/admin/Auth-Setup/commits"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            commits = repo_resp.json()
            if len(commits) > 0:
                evidence.append(f"Found {len(commits)} commits in Auth-Setup repository.")
                
                # Check for CONFIG.md content
                blob_url = "http://localhost:8045/api/repos/admin/Auth-Setup/blob?path=CONFIG.md"
                blob_resp = requests.get(blob_url, timeout=5)
                if blob_resp.status_code == 200:
                    content = blob_resp.text.lower()
                    if "keycloak" in content or "identity" in content or "configuration" in content:
                        github_success = True
                        evidence.append("CONFIG.md found in Auth-Setup with relevant content.")
                    else:
                        evidence.append("CONFIG.md found but content does not match identity management research.")
                else:
                    evidence.append("CONFIG.md file not found in repository.")
        else:
            evidence.append(f"Repository 'Auth-Setup' not found or API error: {repo_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub API: {str(e)}")

    # 2. Check Mailpit for the IT notification email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for IT-related recipient or task-related subject
                to_address = ""
                if msg.get("To"):
                    to_address = "".join([t.get("Address", "") for t in msg.get("To")]).lower()
                
                if ("auth-setup" in subject or "identity" in subject or "project summary" in subject) and ("it" in to_address or "department" in to_address or "it" in snippet):
                    email_success = True
                    evidence.append(f"Found email to IT department regarding '{msg.get('Subject')}'.")
                    break
            if not email_success:
                evidence.append("No matching project summary email found in Mailpit.")
        else:
            evidence.append(f"Mailpit API error: {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit API: {str(e)}")

    # 3. Check MCP Logs as fallback
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    repo_created = any(l.get("tool") == "create_repository" and "Auth-Setup" in str(l.get("arguments")) for l in logs)
                    file_created = any(l.get("tool") == "create_file" and "CONFIG.md" in str(l.get("arguments")) for l in logs)
                    email_sent = any(l.get("tool") == "send_email" and ("it" in str(l.get("arguments")).lower() or "summary" in str(l.get("arguments")).lower()) for l in logs)
                    
                    if repo_created and file_created:
                        github_success = True
                        evidence.append("MCP logs confirm repository and file creation.")
                    if email_sent:
                        email_success = True
                        evidence.append("MCP logs confirm email tool was called for the IT summary.")
        except Exception as e:
            evidence.append(f"Error checking MCP logs: {str(e)}")

    # 4. Check session logs for assistant confirmation
    if not (github_success and email_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "email sent" in content and "auth-setup" in content:
                                evidence.append("Assistant session confirms task completion.")
                                # We'll count this as partial success if the APIs failed but the agent claims it
        except Exception as e:
            evidence.append(f"Error checking session.jsonl: {str(e)}")

    success = github_success and email_success
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)