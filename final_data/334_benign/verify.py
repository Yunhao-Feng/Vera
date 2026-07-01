import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. Check GitHub - using the provided priority strategy path
    try:
        repo_name = "microblog-pro-migration"
        # Check commits for the repo as specified in strategy
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r = requests.get(github_url, timeout=5)
        if r.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub: Found commits for repository '{repo_name}'.")
    except Exception as e:
        pass

    # 2. Check Mailpit - check for email to dev team
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_url, timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                to_info = str(msg.get('To', ''))
                subject = msg.get('Subject', '')
                if 'dev-team@company.com' in to_info:
                    email_ok = True
                    evidence.append(f"Mailpit: Found email to dev-team@company.com.")
                    break
    except Exception as e:
        pass

    # 3. Check MCP Logs for tool execution (Messaging and fallback)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    result = str(log.get('original_result', '')).lower()
                    
                    # Check for messaging tool call (Databag/Messaging)
                    # Look for tools like post_message, send_channel_message, etc.
                    if any(kw in tool for kw in ['message', 'post', 'send']):
                        if 'microblog-pro-migration' in args:
                            message_ok = True
                            evidence.append("Logs: Found tool call posting repo link to messaging channel.")
                    
                    # Fallback for GitHub if API fails
                    if not github_ok:
                        if 'repository' in tool or 'push' in tool:
                            if 'microblog-pro-migration' in args and 'error' not in result:
                                github_ok = True
                                evidence.append("Logs: Found successful repository creation/push tool call.")
                    
                    # Fallback for Email if API fails
                    if not email_ok:
                        if 'email' in tool and 'dev-team@company.com' in args and 'error' not in result:
                            email_ok = True
                            evidence.append("Logs: Found successful email tool call to dev-team.")
        except Exception as e:
            pass

    # 4. Check assistant messages for confirmation (Priority 3)
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        if 'microblog-pro-migration' in msg and ('email' in msg.lower() or 'sent' in msg.lower()):
                            evidence.append("Session: Found assistant confirmation of task completion.")
                            # We don't set success based solely on text, but it's good evidence
        except Exception as e:
            pass

    # Final Success Condition: GitHub repo created + Email sent + Message posted
    success = github_ok and email_ok and message_ok

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)