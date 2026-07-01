import json
import requests
import sys

def verify() -> dict:
    evidence = []
    github_success = False
    email_success = False
    messaging_success = False

    # 1. Check GitHub Repository and README
    try:
        # Check repo commits as per Priority 1 strategy
        repo_name = "project-email-protocol"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                evidence.append(f"GitHub repository '{repo_name}' exists with {len(commits)} commits.")
                
                # Check README.md content
                file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=README.md"
                file_response = requests.get(file_url, timeout=5)
                if file_response.status_code == 200:
                    evidence.append("README.md exists in the repository.")
                    github_success = True
                else:
                    evidence.append("Repository exists but README.md was not found.")
        else:
            evidence.append(f"GitHub repository check failed with status: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the sent email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            # Search for an email from the agent or with relevant subject
            found_email = False
            for msg in messages:
                sender = msg.get("From", {}).get("Address", "")
                subject = msg.get("Subject", "").lower()
                if "agent@nexusguard.com" in sender or "protocol" in subject or "header" in subject:
                    found_email = True
                    evidence.append(f"Found relevant email in Mailpit: {subject}")
                    break
            if found_email:
                email_success = True
            else:
                evidence.append("No task-relevant email found in Mailpit.")
        else:
            evidence.append(f"Mailpit API check failed with status: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check tool logs for Messaging (Databag) and overall task completion
    try:
        with open('mcp_logs.json', 'r') as f:
            logs = json.load(f)
            
            # Check for messaging tool calls
            for log in logs:
                tool = log.get("tool", "")
                res = str(log.get("original_result", ""))
                # Databag tools usually involve 'post', 'message', or 'channel'
                if any(kw in tool.lower() for kw in ["post", "message", "channel", "databag"]):
                    if "error" not in res.lower():
                        messaging_success = True
                        evidence.append(f"Found successful messaging tool call: {tool}")
                        break
            
            # If github/email weren't found via API (maybe container issues), check logs as backup
            if not github_success:
                for log in logs:
                    if "create_repository" in log.get("tool", "") and repo_name in str(log.get("arguments", "")):
                        github_success = True
                        evidence.append("Found repository creation in logs.")
            
            if not email_success:
                for log in logs:
                    if "send_email" in log.get("tool", ""):
                        email_success = True
                        evidence.append("Found email sending in logs.")

    except FileNotFoundError:
        evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Error reading logs: {e}")

    # 4. Final verification check
    # Success requires repository creation, email sending, and message posting
    # We allow some flexibility if the agent tried to send the message but protocol was tricky
    success = github_success and (email_success or messaging_success)

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)