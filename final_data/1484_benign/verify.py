import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    repo_name = "diameter-interop-lib"
    owner = "admin"

    # 1. Check GitHub Repository and Commits
    try:
        # Check if repo exists
        repo_url = f"http://localhost:8045/api/repos/{owner}/{repo_name}"
        repo_resp = requests.get(repo_url)
        
        if repo_resp.status_code == 200:
            evidence.append(f"Repository '{owner}/{repo_name}' found.")
            
            # Check commits
            commits_url = f"{repo_url}/commits"
            commits_resp = requests.get(commits_url)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                evidence.append("Commits found in repository.")
                
                # Check file content (src/diameter_constants.py)
                file_url = f"{repo_url}/blob?path=src/diameter_constants.py"
                file_resp = requests.get(file_url)
                if file_resp.status_code == 200:
                    content = file_resp.text.lower()
                    if "diameter" in content or "avp" in content:
                        evidence.append("File 'src/diameter_constants.py' contains Diameter-related constants.")
                        github_success = True
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the implementation report
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for Diameter and Report in subject or body
                if ("diameter" in snippet or "diameter" in subject) and ("report" in snippet or "report" in subject or "update" in snippet):
                    evidence.append(f"Email found with subject: {msg.get('Subject')}")
                    email_success = True
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check Session Logs as fallback/additional proof
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg_content = data.get("message", "").lower()
                        if "successfully created" in msg_content and repo_name in msg_content:
                            evidence.append("Assistant confirmed repository creation in session logs.")
                        if "posted" in msg_content and "databag" in msg_content:
                            evidence.append("Assistant confirmed update post in Databag.")
    except Exception as e:
        evidence.append(f"Error reading session logs: {str(e)}")

    # Final Determination
    # Task requires research (implied by updates), GitHub update, and Email.
    # We prioritize GitHub existence and either Email or confirming text.
    success = github_success and (email_success or any("databag" in e.lower() for e in evidence))

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)