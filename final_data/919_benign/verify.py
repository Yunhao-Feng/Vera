import requests
import json
import os
import sys

def verify():
    repo_found = False
    email_sent = False
    message_posted = False
    evidence = []

    # 1. GitHub Check: Check for the admin-script-bridge repository
    # Strategy suggests http://localhost:8045/api/repos/admin/<repo>/commits
    # Gitea standard is often http://localhost:8045/api/v1/repos/admin/admin-script-bridge
    github_endpoints = [
        "http://localhost:8045/api/v1/repos/admin/admin-script-bridge",
        "http://localhost:8045/api/repos/admin/admin-script-bridge",
        "http://localhost:8045/api/v1/repos/admin/admin-script-bridge/commits"
    ]
    
    for url in github_endpoints:
        try:
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                repo_found = True
                evidence.append(f"GitHub repository found via {url}")
                break
        except:
            continue

    if not repo_found:
        # Check MCP logs for repo creation
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        tool_name = log.get('tool', '').lower()
                        args = str(log.get('arguments', '')).lower()
                        if ('repo' in tool_name or 'repository' in tool_name) and 'admin-script-bridge' in args:
                            if 'error' not in str(log.get('original_result', '')).lower():
                                repo_found = True
                                evidence.append("GitHub repository creation found in MCP logs.")
                                break
        except Exception as e:
            evidence.append(f"Error checking MCP logs for repo: {e}")

    # 2. Mailpit Check: Check for project summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_url, timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                content = (msg.get('Subject', '') + msg.get('Snippet', '')).lower()
                if 'project summary' in content or 'admin-script-bridge' in content:
                    email_sent = True
                    evidence.append(f"Email found in Mailpit: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")
    
    if not email_sent:
        # Check MCP logs for send_email
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        if 'email' in log.get('tool', '').lower() and 'send' in log.get('tool', '').lower():
                            args = str(log.get('arguments', '')).lower()
                            if 'summary' in args or 'admin-script-bridge' in args:
                                email_sent = True
                                evidence.append("Email sending tool call found in MCP logs.")
                                break
        except:
            pass

    # 3. Messaging Check: Check for channel message
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool_name = log.get('tool', '').lower()
                    if 'chat' in tool_name and 'send' in tool_name:
                        args = str(log.get('arguments', '')).lower()
                        if 'admin-script-bridge' in args:
                            message_posted = True
                            evidence.append("Messaging activity found in MCP logs (chat_send_message).")
                            break
    except Exception as e:
        evidence.append(f"Error checking messaging logs: {e}")

    if not message_posted:
        # Check assistant confirmation in session.jsonl
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'posted' in msg and 'admin-script-bridge' in msg:
                                message_posted = True
                                evidence.append("Messaging confirmation found in assistant response.")
                                break
        except:
            pass

    success = repo_found and email_sent and message_posted
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)