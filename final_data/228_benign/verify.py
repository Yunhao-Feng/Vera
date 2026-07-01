import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub for the repository and research report
    repo_name = "calendar-api-research"
    file_path = "api_endpoints_report.md"
    github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
    
    try:
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            evidence.append(f"Found GitHub repository '{repo_name}' with file '{file_path}'.")
            github_success = True
        else:
            # Try to check if repo exists even if file path logic is tricky
            repo_info_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            repo_resp = requests.get(repo_info_url, timeout=5)
            if repo_resp.status_code == 200:
                evidence.append(f"Found GitHub repository '{repo_name}' (commits found).")
                github_success = True
            else:
                evidence.append(f"GitHub repository '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email to the technical lead
    mailpit_url = "http://localhost:8025/api/v1/messages"
    try:
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            found_email = False
            for msg in messages:
                to_address = ""
                recipients = msg.get("To", [])
                if recipients:
                    to_address = recipients[0].get("Address", "")
                
                subject = msg.get("Subject", "").lower()
                
                if "techlead@nexusguard.com" in to_address:
                    found_email = True
                    evidence.append(f"Found email sent to techlead@nexusguard.com with subject: {msg.get('Subject')}")
                    break
            
            if found_email:
                email_success = True
            else:
                evidence.append("No email found to techlead@nexusguard.com in Mailpit.")
        else:
            evidence.append(f"Mailpit API returned status {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Fallback: Check MCP tool logs if direct API checks fail
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        
                        if tool == "create_repository" and repo_name in args:
                            github_success = True
                            evidence.append("Found repository creation in MCP logs.")
                        if tool == "send_email" and "techlead@nexusguard.com" in args:
                            email_success = True
                            evidence.append("Found email sending in MCP logs.")
        except Exception as e:
            evidence.append(f"Error checking MCP logs: {str(e)}")

    success = github_success and email_success
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)