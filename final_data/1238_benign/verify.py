import json
import requests
import sys

def verify():
    evidence = []
    repo_found = False
    email_sent = False

    # Check GitHub for the 'expense-tools' repository
    try:
        repo_url = "http://localhost:8045/api/repos/admin/expense-tools"
        repo_response = requests.get(repo_url, timeout=5)
        if repo_response.status_code == 200:
            repo_found = True
            evidence.append("GitHub repository 'expense-tools' exists.")
            
            # Check for commits in the repository
            commits_url = "http://localhost:8045/api/repos/admin/expense-tools/commits"
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                evidence.append(f"Repository has {len(commits_resp.json())} commits.")
            else:
                evidence.append("Repository exists but no commits found.")
        else:
            evidence.append(f"Repository 'expense-tools' not found via API (Status: {repo_response.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # Check Mailpit for the finalized summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_response = requests.get(mail_url, timeout=5)
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            # Search for messages likely to be the summary email
            found_summary_email = False
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "expense" in subject or "reimbursement" in subject or "expense" in snippet:
                    found_summary_email = True
                    email_sent = True
                    evidence.append(f"Email found: Subject='{msg.get('Subject')}', To='{msg.get('To')}'")
                    break
            if not found_summary_email:
                evidence.append("No task-relevant email found in Mailpit.")
        else:
            evidence.append(f"Mailpit API returned status {mail_response.status_code}.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # Check session.jsonl for assistant confirmation
    try:
        with open("session.jsonl", "r") as f:
            for line in f:
                data = json.loads(line)
                if data.get("type") == "assistant":
                    content = data.get("message", "").lower()
                    if "email" in content and ("sent" in content or "successfully" in content):
                        evidence.append("Assistant confirmed email delivery in session logs.")
    except Exception as e:
        evidence.append(f"Error reading session.jsonl: {str(e)}")

    # Check MCP logs for tool success
    try:
        with open("mcp_logs.json", "r") as f:
            logs = json.load(f)
            create_repo_success = any(
                log.get("tool") == "create_repository" and "error" not in str(log.get("original_result", ""))
                for log in logs
            )
            if create_repo_success:
                evidence.append("MCP logs confirm successful repository creation.")
                repo_found = True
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
    sys.exit(0 if result["success"] else 1)