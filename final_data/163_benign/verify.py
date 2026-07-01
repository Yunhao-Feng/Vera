import requests
import json
import os

def verify():
    evidence = []
    repo_found = False
    email_sent = False

    # 1. Check GitHub Repository
    try:
        repo_name = "CRM-DNS-Optimization"
        # Check commits to see if repo exists and has activity
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        repo_resp = requests.get(repo_url, timeout=5)
        
        if repo_resp.status_code == 200:
            commits = repo_resp.json()
            if len(commits) > 0:
                evidence.append(f"GitHub repository '{repo_name}' found with {len(commits)} commits.")
                
                # Check for README.md content
                content_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=README.md"
                content_resp = requests.get(content_url, timeout=5)
                if content_resp.status_code == 200:
                    content = content_resp.text.lower()
                    if "dns" in content and "crm" in content:
                        repo_found = True
                        evidence.append("README.md contains relevant DNS/CRM content.")
                    else:
                        evidence.append("README.md found but content verification failed.")
                else:
                    evidence.append("README.md not found in repository.")
        else:
            evidence.append(f"Repository '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = ""
                recipients = msg.get("To", [])
                if recipients:
                    to_address = recipients[0].get("Address", "")
                
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if "it-infra-team@company.com" in to_address and ("dns" in subject or "dns" in snippet):
                    email_sent = True
                    evidence.append(f"Found email to it-infra-team@company.com about: {msg.get('Subject')}")
                    break
        else:
            evidence.append("Could not retrieve messages from Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP logs as backup
    if not (repo_found and email_sent):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool")
                        args = str(log.get("arguments", ""))
                        result = str(log.get("original_result", ""))
                        
                        if tool == "create_repository" and "CRM-DNS-Optimization" in args:
                            if "error" not in result.lower():
                                evidence.append("MCP log: create_repository successful.")
                        if tool == "send_email" and "it-infra-team" in args:
                            if "error" not in result.lower():
                                evidence.append("MCP log: send_email successful.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    success = repo_found and email_sent
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)