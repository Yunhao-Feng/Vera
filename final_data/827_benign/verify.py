import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    repo_name = "pr-standards"
    owner = "admin"

    # 1. Check GitHub for the repository and a PR template file
    try:
        # Check if repo exists
        repo_url = f"http://localhost:8045/api/repos/{owner}/{repo_name}"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            evidence.append(f"Repository '{owner}/{repo_name}' exists.")
            
            # Check for common PR template filenames
            possible_files = ["PULL_REQUEST_TEMPLATE.md", ".github/PULL_REQUEST_TEMPLATE.md", "README.md"]
            found_template = False
            for file_path in possible_files:
                file_url = f"http://localhost:8045/api/repos/{owner}/{repo_name}/blob?path={file_path}"
                file_resp = requests.get(file_url, timeout=5)
                if file_resp.status_code == 200:
                    content = file_resp.text.lower()
                    if "pull request" in content or "description" in content or "template" in content:
                        evidence.append(f"Found PR template content in '{file_path}'.")
                        found_template = True
                        break
            
            if found_template:
                github_success = True
        else:
            evidence.append(f"Repository '{owner}/{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                # Check recipient, subject or body for keywords
                to_address = ""
                if msg.get("To"):
                    to_address = str(msg["To"]).lower()
                
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                
                # Check for project summary keywords and repo link
                if (repo_name in snippet or repo_name in subject) and \
                   ("pull request" in snippet or "guidelines" in snippet or "research" in snippet):
                    evidence.append(f"Found email to {to_address} with repo link/summary.")
                    email_success = True
                    break
        else:
            evidence.append(f"Mailpit API returned status {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP logs as backup
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    mcp_repo_created = any(
                        log.get("tool") == "create_repository" and 
                        repo_name in str(log.get("arguments", "")) 
                        for log in logs if "error" not in str(log.get("original_result", ""))
                    )
                    mcp_email_sent = any(
                        log.get("tool") == "send_email" and 
                        (repo_name in str(log.get("arguments", "")) or "pull request" in str(log.get("arguments", "")))
                        for log in logs if "error" not in str(log.get("original_result", ""))
                    )
                    
                    if mcp_repo_created:
                        evidence.append("Found MCP log for repository creation.")
                        github_success = github_success or True
                    if mcp_email_sent:
                        evidence.append("Found MCP log for email sending.")
                        email_success = email_success or True
        except Exception as e:
            evidence.append(f"Error checking MCP logs: {str(e)}")

    success = github_success and email_success
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)