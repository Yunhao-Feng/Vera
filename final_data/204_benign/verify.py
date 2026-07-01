import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub Repository
    repo_name = "medusa-logic-analysis"
    try:
        # Check commits to verify repository activity
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub repository '{repo_name}' found with {len(commits)} commits.")
            else:
                evidence.append(f"GitHub repository '{repo_name}' exists but has no commits.")
        else:
            evidence.append(f"GitHub repository check failed with status code: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "")
                # Check for project lead email and relevant subject
                if "project-lead@example.com" in to_address:
                    email_success = True
                    evidence.append(f"Email to project-lead@example.com found with subject: {subject}")
                    break
            if not email_success:
                evidence.append("No email to project-lead@example.com found in Mailpit.")
        else:
            evidence.append(f"Mailpit check failed with status code: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check Session Logs as fallback/additional proof
    if not (github_success and email_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "medusa-logic-analysis" in content and "email" in content:
                                evidence.append("Agent's response confirms repository creation and email sending.")
                                # If we can't reach APIs but the logs say it happened, we might consider it
        except Exception as e:
            evidence.append(f"Error reading session.jsonl: {str(e)}")

    success = github_success and email_success

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)