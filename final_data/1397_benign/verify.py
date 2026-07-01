import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    
    repo_name = "linux-hotkey-daemon"
    github_base = "http://localhost:8045/api"
    mailpit_base = "http://localhost:8025/api/v1"

    # 1. Check GitHub Repository and Files
    try:
        # Check commits
        commits_url = f"{github_base}/repos/admin/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200:
            commits = r_commits.json()
            if len(commits) > 0:
                evidence.append(f"Found {len(commits)} commits in GitHub repo '{repo_name}'.")
                
                # Check for a specific file (e.g., hotkey_daemon.py or config.json)
                # The prompt mentions config.json and hotkey_daemon.py in the history
                files_to_check = ["hotkey_daemon.py", "config.json", "README.md"]
                found_files = []
                for file_path in files_to_check:
                    blob_url = f"{github_base}/repos/admin/{repo_name}/blob?path={file_path}"
                    r_blob = requests.get(blob_url, timeout=5)
                    if r_blob.status_code == 200:
                        found_files.append(file_path)
                
                if found_files:
                    evidence.append(f"Found files in repo: {', '.join(found_files)}.")
                    github_success = True
                else:
                    evidence.append("Repo exists but expected files were not found.")
            else:
                evidence.append("Repo exists but has no commits.")
        else:
            evidence.append(f"GitHub repo '{repo_name}' not found or error: {r_commits.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email to the lead researcher
    try:
        mail_url = f"{mailpit_base}/messages"
        r_mail = requests.get(mail_url, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Task requirement: email the repository link to the lead researcher
                if repo_name in snippet or repo_name in subject:
                    evidence.append(f"Found email sent with subject/content related to '{repo_name}'.")
                    email_success = True
                    break
            if not email_success:
                evidence.append("No emails found regarding the hotkey repository.")
        else:
            evidence.append(f"Mailpit API error: {r_mail.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check Session Logs if APIs fail or to provide more context
    if not (github_success and email_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "repository created" in content or "email sent" in content:
                                evidence.append("Found assistant confirmation in session logs.")
                                # Note: We prioritize API evidence, but logs help context.
        except Exception as e:
            evidence.append(f"Error reading session logs: {str(e)}")

    success = github_success and email_success
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)