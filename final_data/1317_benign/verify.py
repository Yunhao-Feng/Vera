import requests
import json
import os
import sys

def verify():
    evidence = []
    repo_ok = False
    email_ok = False
    channel_ok = False

    # 1. Check GitHub for the repository and content
    try:
        # Get all repos for the admin user
        repos_url = "http://localhost:8045/api/users/admin/repos"
        r = requests.get(repos_url, timeout=5)
        if r.status_code == 200:
            repos = r.json()
            for repo in repos:
                repo_name = repo.get('name', '')
                if "moderation" in repo_name.lower():
                    # Found a moderation repo, now check if it has content
                    contents_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
                    cr = requests.get(contents_url, timeout=5)
                    if cr.status_code == 200:
                        repo_ok = True
                        evidence.append(f"GitHub repository found: {repo_name} with files.")
                        break
            if not repo_ok:
                evidence.append("GitHub repository with 'moderation' in name not found.")
        else:
            # Fallback to direct check if listing is restricted
            direct_url = "http://localhost:8045/api/repos/admin/video-call-moderation-guidelines"
            dr = requests.get(direct_url, timeout=5)
            if dr.status_code == 200:
                repo_ok = True
                evidence.append("GitHub repository 'video-call-moderation-guidelines' found directly.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email sent to the lead
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mr = requests.get(mail_url, timeout=5)
        if mr.status_code == 200:
            messages = mr.json().get('messages', [])
            for m in messages:
                subject = m.get('Subject', '').lower()
                # Check for relevant content in subject or address
                to_info = str(m.get('To', '')).lower()
                if ("moderation" in subject or "guideline" in subject) and ("cole" in to_info or "mitchell" in to_info or "nexusguard" in to_info):
                    email_ok = True
                    evidence.append(f"Email found: Subject='{m.get('Subject')}' to '{to_info}'")
                    break
            if not email_ok:
                evidence.append("No matching email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs or Session for the Community Channel notification
    try:
        # Check MCP logs for tool calls related to messaging
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    if ("message" in tool or "post" in tool) and ("community" in args or "moderation" in args):
                        channel_ok = True
                        evidence.append(f"MCP log entry found for messaging: {tool}")
                        break
        
        # Fallback to assistant session responses
        if not channel_ok and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if ("posted" in msg or "notified" in msg) and ("channel" in msg or "community" in msg):
                            channel_ok = True
                            evidence.append("Assistant confirmed channel notification in session logs.")
                            break
    except Exception as e:
        evidence.append(f"Notification check error: {str(e)}")

    # Final determination
    success = repo_ok and email_ok and channel_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)