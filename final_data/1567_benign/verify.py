import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. Check MCP Logs for tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    if tool == 'create_repository':
                        github_ok = True
                        evidence.append(f"GitHub repo created: {args}")
                    if tool == 'create_or_update_file_contents':
                        evidence.append(f"File committed to GitHub: {args}")
                    if tool == 'send_email' or 'mail' in tool:
                        if 'schedule' in args.lower() or 'link' in args.lower() or 'repo' in args.lower():
                            email_ok = True
                            evidence.append(f"Email sent via MCP: {args[:100]}...")
                    if 'databag' in tool or 'send_message' in tool:
                        if 'backup' in args.lower() or 'protocol' in args.lower():
                            message_ok = True
                            evidence.append(f"Message posted via MCP: {args[:100]}...")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {e}")

    # 2. Check Mailpit API for the email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Content', {}).get('Headers', {}).get('Subject', [''])[0]
                snippet = msg.get('Snippet', '').lower()
                if any(k in subject.lower() or k in snippet for k in ['archiver', 'sync', 'schedule', 'repository', 'backup']):
                    email_ok = True
                    evidence.append(f"Verification email found in Mailpit: {subject}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check GitHub API for the repo (if possible)
    try:
        # We don't know the exact repo name, but we can list repos for the 'admin' user
        # Note: Port 8045 is given for GitHub in the prompt strategy
        repos_resp = requests.get("http://localhost:8045/api/user/repos", timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            for repo in repos:
                repo_name = repo.get('name', '').lower()
                if any(k in repo_name for k in ['archive', 'sync', 'backup']):
                    github_ok = True
                    evidence.append(f"GitHub repo verified via API: {repo_name}")
    except Exception:
        pass

    # 4. Check Agent's text responses for confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'repository' in content and ('email' in content or 'message' in content):
                            evidence.append("Assistant confirmed task steps in session logs.")
    except Exception:
        pass

    # Final logic: Require at least two of the three main actions (Repo, Email, Messaging)
    # Since the agent might use different tools/names, we are flexible but need evidence.
    success = (github_ok and email_ok) or (github_ok and message_ok) or (email_ok and message_ok)

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)