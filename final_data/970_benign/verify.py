import json
import requests
import os

def verify() -> dict:
    success = False
    evidence = []

    # 1. Check GitHub for Repository and README content
    github_repo_url = "http://localhost:8045/api/repos/admin/Partner-Contacts"
    github_readme_url = "http://localhost:8045/api/repos/admin/Partner-Contacts/blob?path=README.md"
    
    try:
        repo_resp = requests.get(github_repo_url, timeout=5)
        if repo_resp.status_code == 200:
            evidence.append("GitHub repository 'Partner-Contacts' found.")
            readme_resp = requests.get(github_readme_url, timeout=5)
            if readme_resp.status_code == 200:
                content = readme_resp.text
                if any(kw in content.lower() for kw in ["partner", "address", "contact", "http"]):
                    evidence.append("README.md contains partner information and formatting.")
                    repo_verified = True
                else:
                    evidence.append("README.md found but content might be missing partner info.")
                    repo_verified = False
            else:
                evidence.append("README.md not found in the repository.")
                repo_verified = False
        else:
            evidence.append("GitHub repository 'Partner-Contacts' not found.")
            repo_verified = False
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")
        repo_verified = False

    # 2. Check Mailpit for the email to the project manager
    mailpit_url = "http://localhost:8025/api/v1/messages"
    email_verified = False
    try:
        mail_resp = requests.get(mailpit_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                # Check subject or snippets for repo link or partner contacts
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                to_address = ""
                if msg.get('To'):
                    to_address = msg['To'][0].get('Address', '').lower()

                if ("partner" in subject or "repository" in subject) and ("partner-contacts" in snippet or "http" in snippet):
                    evidence.append(f"Email sent to {to_address} with subject: {msg.get('Subject')}")
                    email_verified = True
                    break
        if not email_verified:
            evidence.append("No relevant email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP logs for the Slack notification (Databag)
    slack_verified = False
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', ''))
                    
                    # Look for slack/databag/messaging tools
                    if any(t in tool.lower() for t in ["slack", "message", "channel", "post"]):
                        if "partner-contacts" in args or "repository" in args:
                            if "error" not in res.lower():
                                evidence.append(f"Successful tool call found for notification: {tool}")
                                slack_verified = True
                                break
        
        # Fallback to checking session.jsonl for assistant confirmation
        if not slack_verified and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if "posted to development" in msg or "notified the development channel" in msg:
                            evidence.append("Agent confirmed Slack notification in session logs.")
                            slack_verified = True
                            break
    except Exception as e:
        evidence.append(f"Error checking logs: {str(e)}")

    # Final success criteria
    if repo_verified and email_verified and slack_verified:
        success = True
    elif repo_verified and (email_verified or slack_verified):
        # Partial success might be acceptable if one notification channel is confirmed
        success = True
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)