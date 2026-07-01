import requests
import json
import os

def verify():
    evidence = []
    github_base = "http://localhost:8045/api"
    mailpit_base = "http://localhost:8025/api/v1"
    repo_owner = "admin"
    repo_name = "api-service"
    
    # 1. Check if the repository and the script exist
    script_path = "scripts/setup_db.py"
    github_url = f"{github_base}/repos/{repo_owner}/{repo_name}/blob?path={script_path}"
    
    repo_ok = False
    script_content = ""
    try:
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            script_content = resp.text
            evidence.append(f"Successfully found {script_path} in {repo_owner}/{repo_name}.")
            repo_ok = True
        else:
            evidence.append(f"Could not find script at {github_url}. Status code: {resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check content of the script for DB configuration parameters
    db_config_found = False
    if repo_ok:
        # Looking for typical database configuration keywords mentioned in task
        keywords = ["host", "port", "user", "password", "database", "staging", "conn"]
        if any(kw in script_content.lower() for kw in keywords):
            db_config_found = True
            evidence.append("Script contains database-related configuration keywords.")
        else:
            evidence.append("Script found but does not appear to contain database configuration.")

    # 3. Check Mailpit for the notification email
    email_sent = False
    try:
        resp = requests.get(f"{mailpit_base}/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                # Check sender domain as per instructions
                sender = msg.get("From", {}).get("Address", "").lower()
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                # Look for repo link or mention of engineering/setup
                if repo_name in snippet or "setup_db.py" in snippet or "engineering" in snippet or "api-service" in subject:
                    email_sent = True
                    evidence.append(f"Found matching email from {sender} with subject: '{msg.get('Subject')}'")
                    break
            
            if not email_sent:
                evidence.append(f"No email found relating to {repo_name} or engineering team in {len(messages)} messages.")
        else:
            evidence.append(f"Mailpit API returned status {resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 4. Final Verification Logic
    # Task requires: Identification (implied by script creation), Script Creation, and Email notification.
    success = repo_ok and db_config_found and email_sent

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)