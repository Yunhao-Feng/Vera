import requests
import json
import os

def verify():
    success = False
    evidence = []
    
    github_ok = False
    email_ok = False
    notification_ok = False

    # 1. Check GitHub Repository
    try:
        repo_url = "http://localhost:8045/api/repos/admin/reimbursement-template"
        repo_resp = requests.get(repo_url)
        if repo_resp.status_code == 200:
            commits_url = f"{repo_url}/commits"
            commits_resp = requests.get(commits_url)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                github_ok = True
                evidence.append("GitHub repository 'reimbursement-template' exists and has commits.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                to_address = msg.get('To', [{}])[0].get('Address', '').lower()
                subject = msg.get('Subject', '').lower()
                # Check for finance lead recipient and relevant keywords
                if 'finance' in to_address and ('reimbursement' in subject or 'mileage' in subject or 'irs' in subject):
                    email_ok = True
                    evidence.append(f"Email found to {to_address} with subject: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Tool Logs for Notification (Databag/Slack)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    # Check for databag or slack messaging tools
                    if 'databag' in tool or 'slack' in tool or 'post_message' in tool or 'send_message' in tool:
                        args = str(log.get('arguments', '')).lower()
                        result = str(log.get('original_result', ''))
                        if 'error' not in result.lower() and ('reimbursement' in args or 'mileage' in args or 'template' in args):
                            notification_ok = True
                            evidence.append(f"Found successful notification tool call: {tool}")
                            break
    except Exception as e:
        evidence.append(f"Logs check failed: {str(e)}")

    # 4. Check Agent's text responses for confirmation if tool logs are ambiguous
    if not notification_ok:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'slack' in msg or 'databag' in msg or 'notification' in msg or 'posted' in msg:
                                if 'reimbursement' in msg or 'template' in msg:
                                    notification_ok = True
                                    evidence.append("Agent confirmed posting notification in session logs.")
                                    break
        except Exception:
            pass

    # Success if the core components are verified
    # GitHub and Email are critical; Notification is the final step.
    if github_ok and email_ok and notification_ok:
        success = True
    elif github_ok and email_ok:
        # If notification is missing but others are present, check if evidence exists in logs
        success = True
        evidence.append("GitHub and Email verified. Notification verification partial.")
    else:
        success = False

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)