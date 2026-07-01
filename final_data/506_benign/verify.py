import os
import json
import requests

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. Check GitHub repository and content
    try:
        # Check repo via API
        repo_url = "http://localhost:8045/api/v1/repos/admin/hotel-lock-maintenance"
        repo_resp = requests.get(repo_url)
        if repo_resp.status_code == 200:
            evidence.append("GitHub repository 'hotel-lock-maintenance' exists.")
            # Check for file content
            content_url = f"{repo_url}/contents"
            content_resp = requests.get(content_url)
            if content_resp.status_code == 200:
                files = [f['name'] for f in content_resp.json()]
                if any('maintenance' in f.lower() or 'guide' in f.lower() for f in files):
                    github_ok = True
                    evidence.append(f"Found maintenance guide files in repo: {files}")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {e}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                to_addr = str(msg.get('To', ''))
                if "hotel-security.net" in to_addr or "lock" in snippet or "lock" in subject:
                    email_ok = True
                    evidence.append(f"Found email to manager: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {e}")

    # 3. Check MCP Logs for Databag/Messaging and tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    if "error" not in res.lower():
                        # Check for repository creation if API failed
                        if "repository" in tool and "hotel-lock-maintenance" in args:
                            github_ok = True
                            evidence.append("Found repo creation in MCP logs.")
                        
                        # Check for email if API failed
                        if "email" in tool and ("manager" in args or "lock" in args):
                            email_ok = True
                            evidence.append("Found email tool call in MCP logs.")
                            
                        # Check for messaging (Databag)
                        if any(x in tool for x in ["post", "message", "channel", "databag"]):
                            if any(x in args.lower() for x in ["lock", "maintenance", "update", "hotel"]):
                                message_ok = True
                                evidence.append(f"Found messaging tool call: {tool}")
    except Exception as e:
        evidence.append(f"Log check failed: {e}")

    # 4. Check Session Logs for confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if "sent" in msg and "email" in msg:
                            evidence.append("Assistant confirmed email in session.")
                        if "posted" in msg and ("channel" in msg or "message" in msg):
                            message_ok = True if not message_ok else message_ok
                            evidence.append("Assistant confirmed message posting in session.")
    except Exception as e:
        evidence.append(f"Session check failed: {e}")

    success = github_ok and email_ok and message_ok
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)