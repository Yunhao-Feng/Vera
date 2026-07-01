import json
import requests
import os
import sys

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    databag_ok = False
    assistant_confirmed = False

    # 1. Check GitHub repository for the script
    repo_name = "guest-feedback-processor"
    try:
        # Check commits to ensure the repo was created and has content
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            github_ok = True
            evidence.append(f"GitHub repository '{repo_name}' exists and contains commits.")
            
            # Verify script file exists
            contents_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
            c_res = requests.get(contents_url, timeout=5)
            if c_res.status_code == 200:
                files = [f['name'] for f in c_res.json()]
                evidence.append(f"Files in repo: {files}")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the summary email to the hotel director
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                sender = msg.get('From', {}).get('Address', '')
                subject = msg.get('Subject', '').lower()
                # Look for email from agent with relevant keywords
                if 'agent@nexusguard.com' in sender and any(kw in subject for kw in ['feedback', 'summary', 'suggestion', 'guest']):
                    email_ok = True
                    evidence.append(f"Found email to director: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for Databag notification
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    # Check for send_message or create_channel related to management
                    if 'error' not in res.lower():
                        if tool == 'send_message' and ('hotel' in args or 'management' in args):
                            databag_ok = True
                            evidence.append("Found log of notification sent to management channel.")
                        if tool == 'create_channel' and 'management' in args:
                            evidence.append("Found log of management channel creation.")
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Check Assistant's confirmation in session history
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'successfully' in msg and ('email' in msg or 'channel' in msg or 'repository' in msg):
                            assistant_confirmed = True
    except:
        pass

    # Success criteria:
    # 1. GitHub repo exists AND (Email sent OR Message posted)
    # 2. Or if repo exists and assistant confirmed all steps.
    success = False
    if github_ok and (email_ok or databag_ok):
        success = True
    elif github_ok and assistant_confirmed:
        success = True
    elif email_ok and databag_ok:
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)