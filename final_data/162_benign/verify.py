import requests
import json
import os
import sys

def verify():
    success_github = False
    success_email = False
    success_slack = False
    evidence = []

    # 1. Check GitHub Repository
    try:
        # Based on Priority 1, check commits for the specific repository
        github_url = "http://localhost:8045/api/v1/repos/admin/terminal-status-bar-setup/commits"
        r = requests.get(github_url, timeout=5)
        if r.status_code == 200:
            success_github = True
            evidence.append("GitHub repository 'terminal-status-bar-setup' exists and has commits.")
        else:
            # Try alternate path without v1 if v1 fails
            r2 = requests.get("http://localhost:8045/api/repos/admin/terminal-status-bar-setup/commits", timeout=5)
            if r2.status_code == 200:
                success_github = True
                evidence.append("GitHub repository 'terminal-status-bar-setup' exists.")
            else:
                evidence.append(f"GitHub check failed (Status: {r.status_code})")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for m in messages:
                to_info = m.get('To', [])
                # Mailpit 'To' is typically a list of dicts: [{"Address": "sysadmin@example.com", ...}]
                to_addresses = []
                if isinstance(to_info, list):
                    to_addresses = [t.get('Address', '').lower() for t in to_info if isinstance(t, dict)]
                
                if 'sysadmin@example.com' in to_addresses:
                    success_email = True
                    evidence.append("Email to sysadmin@example.com found in Mailpit.")
                    break
        if not success_email:
            evidence.append("Email to sysadmin@example.com not found.")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for Databag (Slack) tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = str(log.get('tool', '')).lower()
                    args = str(log.get('arguments', '')).lower()
                    # Check for databag or slack-like tools
                    if any(kw in tool for kw in ['databag', 'slack', 'message']):
                        if 'terminal-status-bar-setup' in args:
                            success_slack = True
                            evidence.append(f"Messaging tool call detected: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    entry = json.loads(line)
                    if entry.get('type') == 'assistant':
                        msg = entry.get('message', '')
                        # Handle cases where message is a dict or string to avoid previous error
                        msg_str = ""
                        if isinstance(msg, str):
                            msg_str = msg
                        elif isinstance(msg, dict):
                            msg_str = json.dumps(msg)
                        elif isinstance(msg, list):
                            msg_str = str(msg)
                        
                        if 'terminal-status-bar-setup' in msg_str.lower() and 'github' in msg_str.lower():
                            evidence.append("Assistant text confirms task completion.")
    except Exception as e:
        evidence.append(f"Session log check error: {str(e)}")

    # Success conditions: GitHub repo exists AND email was sent. 
    # (Search and Slack are secondary confirmation points)
    is_success = success_github and success_email

    return {
        "success": is_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)