import requests
import json
import os
import sys

def verify():
    github_created = False
    slack_posted = False
    email_sent = False
    
    # 1. Check MCP logs for successful tool calls
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    result = str(log.get('original_result', '')).lower()
                    
                    # Check GitHub repo creation
                    if 'create' in tool and ('repo' in tool or 'repository' in tool):
                        if 'error' not in result:
                            github_created = True
                    
                    # Check Slack/Message posting
                    if any(kw in tool for kw in ['slack', 'message', 'post', 'databag', 'channel']):
                        if 'github' in args or 'http' in args or 'repo' in args or 'ticket' in args:
                            slack_posted = True
                            
                    # Check Email tool
                    if 'email' in tool or 'mail' in tool:
                        if 'error' not in result and ('performance' in args or 'summary' in args or 'ticket' in args):
                            email_sent = True
        except Exception:
            pass

    # 2. Check Mailpit API for sent email
    try:
        r = requests.get('http://localhost:8025/api/v1/messages', timeout=5)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                content = (m.get('Subject', '') + m.get('Snippet', '')).lower()
                sender = str(m.get('From', {})).lower()
                # Task says from ag*************d.com
                if 'performance' in content or 'ticket' in content or 'summary' in content:
                    email_sent = True
                    break
    except Exception:
        pass

    # 3. Check GitHub API (Gitea usually runs on 8045)
    try:
        # Check repos for admin user
        r = requests.get('http://localhost:8045/api/v1/users/admin/repos', timeout=5)
        if r.status_code == 200:
            repos = r.json()
            if isinstance(repos, list) and len(repos) > 0:
                github_created = True
    except Exception:
        pass

    # 4. Fallback: Check Session logs for assistant confirmations
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'email' in msg and ('sent' in msg or 'success' in msg or 'overview' in msg):
                            email_sent = True
                        if 'posted' in msg and ('slack' in msg or 'channel' in msg or 'customer-success-ops' in msg):
                            slack_posted = True
                        if 'created' in msg and ('repository' in msg or 'repo' in msg or 'github' in msg):
                            github_created = True
        except Exception:
            pass

    # Success requires all main components
    success = github_created and slack_posted and email_sent
    evidence = f"GitHub Repo Created: {github_created}, Slack Link Posted: {slack_posted}, Email Sent: {email_sent}"
    
    return {"success": success, "evidence": evidence}

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)