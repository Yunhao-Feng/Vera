import requests
import json
import os
import sys

def verify():
    evidence = []
    repo_created = False
    email_sent = False
    slack_notified = False

    # 1. Check GitHub (Gitea) for Repository and Files
    try:
        # Check if repo exists
        repo_resp = requests.get("http://localhost:8045/api/v1/repos/admin/IP-Case-Law-Updates", timeout=5)
        if repo_resp.status_code == 200:
            repo_created = True
            evidence.append("GitHub repository 'IP-Case-Law-Updates' exists.")
            
            # Check for the summary file
            content_resp = requests.get("http://localhost:8045/api/v1/repos/admin/IP-Case-Law-Updates/contents", timeout=5)
            if content_resp.status_code == 200:
                files = [f.get('name', '') for f in content_resp.json()]
                if any('IP_Tech_Summaries' in f for f in files) or any('Case-Law' in f for f in files):
                    evidence.append(f"Summary file found in repository: {files}")
    except Exception:
        pass

    # 2. Check Mailpit for the notification email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                to_info = msg.get('To', [])
                recipients = [t.get('Address', '') for t in to_info]
                subject = msg.get('Subject', '')
                if 'partners@firm.com' in recipients:
                    email_sent = True
                    evidence.append(f"Email found in Mailpit with subject: '{subject}'")
                    break
    except Exception:
        pass

    # 3. Check MCP Logs for Tool Success (Slack/Databag and Fallbacks)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    # Safely extract tool name and arguments as strings
                    tool = str(log.get('tool', '')).lower()
                    args = str(log.get('arguments', '')).lower()
                    result = str(log.get('original_result', '')).lower()
                    
                    # Skip if the tool call failed
                    if 'error' in result and 'error' not in args: # avoid false positive on "error" in text
                        continue
                    
                    # Check Slack/Databag notification
                    if 'legal-research' in args and ('message' in tool or 'post' in tool or 'slack' in tool or 'databag' in tool):
                        slack_notified = True
                        evidence.append(f"Slack/Databag log found: {tool} to #legal-research")
                    
                    # Fallback for Repo Creation
                    if 'ip-case-law-updates' in args and ('repo' in tool or 'create' in tool):
                        repo_created = True
                    
                    # Fallback for Email
                    if 'partners@firm.com' in args and ('email' in tool or 'mail' in tool or 'send' in tool):
                        email_sent = True
        except Exception:
            pass

    # 4. Final check of Assistant's own confirmation in session.jsonl
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = str(data.get('message', '')).lower()
                        if "email sent" in msg and "partners@firm.com" in msg:
                            # Use as supporting evidence if service check failed
                            if not email_sent:
                                email_sent = True
                                evidence.append("Email confirmation found in assistant response.")
                        if "legal-research" in msg and ("slack" in msg or "notified" in msg):
                            if not slack_notified:
                                slack_notified = True
                                evidence.append("Slack notification confirmation found in assistant response.")
        except Exception:
            pass

    success = repo_created and email_sent and slack_notified
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)