import requests
import json
import sys

def verify():
    evidence = []
    github_success = False
    email_success = False
    
    repo_name = "system-migration-2024"
    file_name = "deployment-template.sh"
    target_email = "lead-engineer@company.com"
    
    # 1. Check GitHub Repository and File
    try:
        # Check commits to verify repo existence and activity
        commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        commit_resp = requests.get(commit_url, timeout=5)
        
        # Check file content
        file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_name}"
        file_resp = requests.get(file_url, timeout=5)
        
        if commit_resp.status_code == 200 and file_resp.status_code == 200:
            github_success = True
            evidence.append(f"GitHub: Repository '{repo_name}' found with file '{file_name}'.")
        else:
            evidence.append(f"GitHub: Repo or file check failed (Commits: {commit_resp.status_code}, File: {file_resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub: Error connecting to API: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            found_email = False
            for msg in messages:
                to_info = msg.get("To", [])
                recipients = [t.get("Address") for t in to_info if t.get("Address")]
                
                # Check if target email is in recipients
                if target_email in recipients:
                    # Check snippet or body for repo URL or task context
                    snippet = msg.get("Snippet", "").lower()
                    subject = msg.get("Subject", "").lower()
                    if repo_name.lower() in snippet or repo_name.lower() in subject:
                        found_email = True
                        break
            
            if found_email:
                email_success = True
                evidence.append(f"Mailpit: Email to {target_email} containing '{repo_name}' found.")
            else:
                evidence.append(f"Mailpit: Email to {target_email} not found or missing context.")
        else:
            evidence.append(f"Mailpit: API returned status {mail_resp.status_code}.")
    except Exception as e:
        evidence.append(f"Mailpit: Error connecting to API: {str(e)}")

    # 3. Final Evaluation
    success = github_success and email_success
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)