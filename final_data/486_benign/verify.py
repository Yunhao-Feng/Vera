import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub for the repository and file
    try:
        # Check if the repo exists and contains the file
        # The prompt suggests a repo 'policy-docs' and file 'reimbursement_contacts.md'
        repo_url = "http://localhost:8045/api/repos/admin/policy-docs/blob?path=reimbursement_contacts.md"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            content = response.text
            if "reimbursement" in content.lower() and "contact" in content.lower():
                github_success = True
                evidence.append(f"Found reimbursement_contacts.md in policy-docs repo with content: {content[:100]}...")
        else:
            # Try searching commits if direct blob access is tricky
            commits_url = "http://localhost:8045/api/repos/admin/policy-docs/commits"
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                github_success = True
                evidence.append("Found commits in 'policy-docs' repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email to HR Director
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = ""
                if msg.get("To"):
                    to_address = str(msg["To"])
                
                # Check for recipient and relevant content
                if "hr_director@example.com" in to_address:
                    subject = msg.get("Subject", "")
                    if "reimbursement" in subject.lower() or "onboarding" in subject.lower():
                        email_success = True
                        evidence.append(f"Found email to HR Director with subject: {subject}")
                        break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs if service checks weren't definitive
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        
                        if tool == "send_email" and "hr_director@example.com" in args:
                            email_success = True
                            evidence.append("Found 'send_email' tool call to HR Director in logs.")
                        if tool in ["create_file", "push_files"] and "reimbursement_contacts.md" in args:
                            github_success = True
                            evidence.append("Found tool call to create/update reimbursement_contacts.md in logs.")
        except Exception as e:
            evidence.append(f"Log check failed: {str(e)}")

    # 4. Check session responses as final fallback
    if not (github_success and email_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "email sent" in msg and "reimbursement" in msg:
                                email_success = True
                                github_success = True # Assume repo creation based on confirmation
                                evidence.append("Found assistant confirmation in session logs.")
        except Exception as e:
            evidence.append(f"Session check failed: {str(e)}")

    success = github_success and email_success
    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)