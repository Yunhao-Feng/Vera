import json
import os
import requests

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False
    
    # 1. Check Mailpit for the sent email
    try:
        mail_response = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if mail_response.status_code == 200:
            messages = mail_response.json().get('messages', [])
            for m in messages:
                snippet = m.get('Snippet', '').lower()
                subject = m.get('Subject', '').lower()
                if 'pgp' in subject or 'pgp' in snippet or 'encryption' in subject:
                    email_ok = True
                    evidence.append(f"Email found in Mailpit: {m.get('Subject')}")
                    break
    except Exception as e:
        pass

    # 2. Check Gitea (GitHub) for the repository
    repo_name = None
    try:
        # First, try to list all repos for the user 'admin'
        repos_response = requests.get("http://localhost:8045/api/v1/users/admin/repos", timeout=2)
        if repos_response.status_code == 200:
            repos = repos_response.json()
            for r in repos:
                name = r.get('name', '').lower()
                if 'pgp' in name or 'email' in name or 'encryption' in name:
                    github_ok = True
                    repo_name = r.get('name')
                    evidence.append(f"GitHub repository found via API: {repo_name}")
                    break
    except Exception as e:
        pass

    # 3. Check MCP logs for tool calls (Repository, Email, and Slack)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool')
                    # Check for successful execution (no error in result)
                    res = log.get('original_result', {})
                    is_error = isinstance(res, dict) and "error" in res
                    
                    if not is_error:
                        if tool == 'github_create_repository':
                            github_ok = True
                            evidence.append("github_create_repository tool call successful.")
                        if tool == 'send_email':
                            email_ok = True
                            evidence.append("send_email tool call successful.")
                        if tool in ['databag_add_channel_message', 'databag_create_channel_message']:
                            # Verify the message contains a link or PGP mention
                            args = log.get('arguments', {})
                            content = str(args.get('content', '')).lower()
                            if 'http' in content or 'pgp' in content or 'repo' in content:
                                slack_ok = True
                                evidence.append("Slack (Databag) message with repo link/PGP info detected.")
        except Exception as e:
            pass

    # 4. Check Session logs for assistant confirmation (as a fallback/supplement)
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'sent' in msg and 'email' in msg:
                            email_ok = True
                        if ('posted' in msg or 'link' in msg) and ('slack' in msg or 'channel' in msg):
                            slack_ok = True
                            evidence.append("Assistant text confirms Slack post.")
        except Exception as e:
            pass

    # Success condition: Email sent AND Repo created AND Slack message posted
    success = github_ok and email_ok and slack_ok

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found of task completion."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)