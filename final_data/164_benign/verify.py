import requests
import json
import os

def verify():
    evidence = []
    repo_name = "firmware-deployment-configs"
    target_email = "engineering-dev@nexusguard.com"
    
    # 1. Check GitHub Repository and Files
    github_success = False
    try:
        # Check if repo exists
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url)
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' found.")
            
            # Check for specific files in the repo
            files_to_check = ["deploy_updates.py", "firmware_spec.yaml"]
            found_files = []
            for file_path in files_to_check:
                file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
                file_resp = requests.get(file_url)
                if file_resp.status_code == 200:
                    found_files.append(file_path)
            
            if found_files:
                evidence.append(f"Found files in repo: {', '.join(found_files)}")
                github_success = True
            else:
                evidence.append("GitHub repo found but target files were missing.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the final deployment plan email
    email_success = False
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = ""
                if msg.get("To"):
                    to_address = msg["To"][0]["Address"]
                
                subject = msg.get("Subject", "")
                
                # Check if email matches target criteria
                if to_address == target_email and ("Rack A14" in subject or "Deployment Plan" in subject):
                    evidence.append(f"Email sent to {target_email} with subject: '{subject}'")
                    email_success = True
                    break
            
            if not email_success:
                evidence.append(f"No matching email to {target_email} found in Mailpit.")
        else:
            evidence.append(f"Mailpit API returned status {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Fallback: Check MCP Logs if APIs didn't give full confirmation
    mcp_confirmed = False
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                created_repo = any(log.get("tool") == "create_repository" and repo_name in str(log.get("arguments")) for log in logs)
                sent_email = any(log.get("tool") == "send_email" and target_email in str(log.get("arguments")) for log in logs)
                
                if created_repo: evidence.append("MCP logs confirm create_repository call.")
                if sent_email: evidence.append("MCP logs confirm send_email call.")
                
                if created_repo and sent_email:
                    mcp_confirmed = True
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # Overall success logic
    # The task requires repo creation, script storage, and email notification.
    success = (github_success and email_success) or (mcp_confirmed)
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)