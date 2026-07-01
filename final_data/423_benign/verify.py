import requests
import json
import os

def verify():
    evidence = []
    repo_found = False
    readme_correct = False
    email_sent = False

    # 1. Check GitHub Repository
    try:
        repo_url = "http://localhost:8045/api/repos/admin/project-dashboard-template"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            repo_found = True
            evidence.append("GitHub repository 'project-dashboard-template' exists.")
            
            # Check README content
            readme_url = f"{repo_url}/blob?path=README.md"
            readme_resp = requests.get(readme_url, timeout=5)
            if readme_resp.status_code == 200:
                content = readme_resp.text.lower()
                if "react" in content or "tailwind" in content:
                    readme_correct = True
                    evidence.append("README.md contains React or Tailwind references.")
        else:
            evidence.append(f"GitHub repository check failed with status: {repo_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for email to dev-team@example.com
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = ""
                # Mailpit structure: To field is often in "To" or metadata
                recipients = [r.get("Address") for r in msg.get("To", [])]
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if "dev-team@example.com" in recipients:
                    if "project-dashboard-template" in snippet or "react" in snippet:
                        email_sent = True
                        evidence.append(f"Email to dev-team@example.com found with subject: {msg.get('Subject')}")
                        break
        else:
            evidence.append(f"Mailpit check failed with status: {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs as fallback
    if not (repo_found and email_sent):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        
                        if tool == "create_repository" and "project-dashboard-template" in args:
                            repo_found = True
                            evidence.append("Found repository creation in MCP logs.")
                        if tool == "send_email" and "dev-team@example.com" in args:
                            email_sent = True
                            evidence.append("Found email sending in MCP logs.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    success = repo_found and email_sent
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)