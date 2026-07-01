import requests
import json
import sys

def verify():
    success = False
    evidence = []
    
    github_verified = False
    email_verified = False

    # 1. Check GitHub repository and the specific script file
    try:
        repo_owner = "admin"
        repo_name = "survey-analytics-pro"
        file_path = "survey_filter.py"
        
        # Verify repo existence and commits
        commits_url = f"http://localhost:8045/api/repos/{repo_owner}/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        
        if r_commits.status_code == 200:
            # Verify specific file existence via blob endpoint as specified in requirements
            file_url = f"http://localhost:8045/api/repos/{repo_owner}/{repo_name}/blob?path={file_path}"
            r_file = requests.get(file_url, timeout=5)
            
            if r_file.status_code == 200:
                github_verified = True
                evidence.append(f"Evidence Found: Repository '{repo_name}' exists and contains '{file_path}'.")
            else:
                evidence.append(f"Partial Evidence: Repository found, but file '{file_path}' not found at {file_url}.")
        else:
            evidence.append(f"Evidence Missing: Repository '{repo_name}' not found (Status {r_commits.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the notification email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mail_url, timeout=5)
        
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            target_recipient = "admin@company.com"
            found_email = False
            
            for msg in messages:
                recipients = [to.get("Address") for to in msg.get("To", [])]
                subject = msg.get("Subject", "").lower()
                
                # Check for recipient and keywords in subject or content
                if target_recipient in recipients:
                    if "survey" in subject or "dashboard" in subject or "review" in subject:
                        found_email = True
                        evidence.append(f"Evidence Found: Email sent to '{target_recipient}' with subject '{msg.get('Subject')}'.")
                        break
            
            if found_email:
                email_verified = True
            else:
                evidence.append(f"Evidence Missing: No relevant email to '{target_recipient}' found in Mailpit.")
        else:
            evidence.append(f"Error: Mailpit API returned status {r_mail.status_code}.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # Final Success Condition
    success = github_verified and email_verified
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)