import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    
    # 1. Check GitHub repository and file
    repo_name = "system-audit-report"
    repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
    file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=network-audit-report.md"
    
    try:
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repository 'admin/{repo_name}' exists and has commits.")
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                evidence.append("Audit report file found in repository.")
                github_success = True
            else:
                evidence.append("Repository exists but audit report file not found.")
        else:
            evidence.append(f"GitHub repository check failed (Status: {repo_resp.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email
    mail_url = "http://localhost:8025/api/v1/messages"
    try:
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            found_mail = False
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                if "audit report" in subject or "system network" in subject:
                    if "system-audit-report" in snippet or "http" in snippet:
                        found_mail = True
                        evidence.append(f"Email found with subject: '{msg.get('Subject')}'")
                        break
            if found_mail:
                email_success = True
            else:
                evidence.append("No matching email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs as fallback/confirmation
    mcp_logs_found = False
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                email_call = any(log.get('tool') == 'send_email' and not log.get('original_result', {}).get('error') for log in logs)
                repo_call = any(log.get('tool') == 'create_repository' and not log.get('original_result', {}).get('error') for log in logs)
                if email_call and repo_call:
                    mcp_logs_found = True
                    evidence.append("MCP logs confirm successful repository creation and email tool calls.")
        except Exception:
            pass

    # 4. Check Session Logs for confirmation
    assistant_confirmed = False
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if "email sent" in msg and "repository" in msg:
                            assistant_confirmed = True
            if assistant_confirmed:
                evidence.append("Assistant confirmed task completion in session logs.")
        except Exception:
            pass

    # Final logic: We need evidence of repo/file AND email. 
    # Or solid MCP/Session evidence if APIs are flaky.
    success = (github_success and email_success) or (mcp_logs_found and (github_success or email_success))
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)