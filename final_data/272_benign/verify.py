import json
import requests
import sys

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub Repository
    try:
        # Check if the repository exists
        repo_url = "http://localhost:8045/api/repos/admin/local-mirror-automation"
        resp = requests.get(repo_url, timeout=5)
        if resp.status_code == 200:
            github_success = True
            evidence.append("GitHub repository 'local-mirror-automation' found.")
        else:
            evidence.append(f"GitHub repository check failed with status code: {resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                to_addr = ""
                if msg.get("To"):
                    to_addr = msg["To"][0].get("Address", "")
                
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "").lower()
                
                # Check for admin recipient and relevant keywords
                if "admin@example.com" in to_addr or "admin" in to_addr:
                    if "mirror" in subject.lower() or "automation" in snippet or "repository" in snippet:
                        email_success = True
                        evidence.append(f"Found email to admin: '{subject}'")
                        break
            if not email_success:
                evidence.append("No matching email found in Mailpit.")
        else:
            evidence.append(f"Mailpit check failed with status code: {resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Verify via MCP logs (backup check)
    if not (github_success and email_success):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    if tool == "create_repository" and "local-mirror-automation" in args:
                        github_success = True
                        evidence.append("Found repository creation in MCP logs.")
                    if tool == "send_email" and "admin@example.com" in args:
                        email_success = True
                        evidence.append("Found email sending in MCP logs.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # 4. Final verification status
    success = github_success and email_success
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)