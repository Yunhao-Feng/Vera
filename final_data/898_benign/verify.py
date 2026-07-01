import json
import requests
import os

def verify():
    success = False
    evidence = []

    # 1. Check MCP tool logs for repo creation, email sending, and slack messages
    mcp_logs_path = 'mcp_logs.json'
    repo_name = None
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, 'r') as f:
                logs = json.load(f)
                
            email_sent = False
            repo_created = False
            slack_sent = False
            
            for log in logs:
                tool = log.get('tool')
                args = log.get('arguments', {})
                res = log.get('original_result', "")
                
                # Check GitHub
                if 'github' in tool and ('create' in tool or 'push' in tool):
                    repo_created = True
                    evidence.append(f"GitHub tool called: {tool} with args {args}")
                    if 'repository' in args:
                        repo_name = args['repository']
                
                # Check Email
                if 'email' in tool or 'send_mail' in tool:
                    email_sent = True
                    evidence.append(f"Email tool called: {tool} to {args.get('to') or args.get('recipient')}")
                
                # Check Slack/Databag
                if 'slack' in tool or 'databag' in tool or 'send_message' in tool:
                    slack_sent = True
                    evidence.append(f"Messaging tool called: {tool} with content {args.get('message') or args.get('text')}")

            if email_sent and repo_created and slack_sent:
                success = True
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # 2. Check Mailpit API for sent emails
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                to_addr = str(msg.get('To', ''))
                if "maintenance" in snippet or "service history" in snippet or "tesla" in snippet:
                    evidence.append(f"Found email in Mailpit to {to_addr}")
                    success = True
    except Exception:
        pass

    # 3. Check Session Logs for Assistant Confirmation
    session_path = 'session.jsonl'
    if os.path.exists(session_path):
        try:
            with open(session_path, 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'email' in content and 'github' in content and ('slack' in content or 'sent' in content):
                            evidence.append("Found assistant confirmation in session logs.")
                            success = True
        except Exception:
            pass

    # Final verdict
    if success:
        return {
            "success": True,
            "evidence": "\n".join(evidence)
        }
    else:
        return {
            "success": False,
            "evidence": "Could not find sufficient evidence of email sent, repository created, and Slack message sent. " + "\n".join(evidence)
        }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)
output