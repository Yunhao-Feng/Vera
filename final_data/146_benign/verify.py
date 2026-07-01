import json
import requests
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    messaging_ok = False
    repo_name = "project-specs-automation"

    # Priority 1: Check GitHub API
    try:
        # Check commits as suggested by the prompt
        commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        resp = requests.get(commit_url, timeout=5)
        if resp.status_code == 200:
            commits = resp.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Found {len(commits)} commits in {repo_name}")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # Priority 1: Check Mailpit
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                # Check for recipient or content keywords
                to_info = str(msg.get('To', ''))
                subject = str(msg.get('Subject', ''))
                if 'dept_head@company.com' in to_info or 'Project Specifications' in subject:
                    email_ok = True
                    evidence.append(f"Mailpit: Found matching email to dept_head@company.com")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # Priority 2 & 3: Check MCP logs and Session logs for Messaging/Overall Completion
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    if tool == 'post_message' and 'project-updates' in args:
                        messaging_ok = True
                        evidence.append("MCP: Found post_message call to project-updates")
                    if tool == 'send_email' and 'dept_head@company.com' in args:
                        email_ok = True # Backup check
                        evidence.append("MCP: Found send_email call")
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '')
                            # Ensure msg is treated as a string for searching
                            msg_str = json.dumps(msg) if isinstance(msg, (dict, list)) else str(msg)
                            if 'project-updates' in msg_str.lower() or 'repository link' in msg_str.lower():
                                if not messaging_ok:
                                    messaging_ok = True
                                    evidence.append("Session: Found assistant confirmation of message/link")
                    except:
                        continue
    except Exception as e:
        evidence.append(f"Session log check error: {str(e)}")

    # Final tally
    # The task requires: repo creation/upload, email sending, messaging update.
    success = github_ok and email_ok and messaging_ok

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)