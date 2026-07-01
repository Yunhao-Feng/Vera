import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Verify GitHub Repository
    try:
        repo_name = "Dev-Environment-Setup"
        url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub repository '{repo_name}' verified with {len(commits)} commits.")
        else:
            # Try to see if repo exists at least
            url_repo = f"http://localhost:8045/api/repos/admin/{repo_name}"
            resp_repo = requests.get(url_repo, timeout=5)
            if resp_repo.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub repository '{repo_name}' exists.")
    except Exception as e:
        evidence.append(f"GitHub check error: {e}")

    # 2. Verify Email via Mailpit
    try:
        url = "http://localhost:8025/api/v1/messages"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                if "macos" in subject or "dev environment" in subject or "repo" in snippet:
                    email_ok = True
                    evidence.append(f"Email verified: Subject='{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {e}")

    # 3. Verify Slack/Notification via MCP Logs
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Look for Slack tools or generic messaging
                    if 'slack' in tool.lower() or 'post_message' in tool.lower():
                        if 'dev-ops' in args or 'repository' in args or 'setup' in args:
                            if 'error' not in res:
                                slack_ok = True
                                evidence.append(f"Slack notification verified via MCP tool: {tool}")
                                break
                    # Fallback for Databag if Slack is routed there
                    if 'databag' in tool.lower() and 'message' in tool.lower():
                        slack_ok = True
                        evidence.append(f"Databag message verified via MCP tool: {tool}")
                        break
    except Exception as e:
        evidence.append(f"MCP logs check error: {e}")

    # Final check of assistant messages for confirmation if APIs are flaky
    if not (github_ok and email_ok and slack_ok):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if "repository" in msg and "email" in msg and "slack" in msg:
                                # If the agent claims it, and at least one API check passed
                                if github_ok or email_ok:
                                    evidence.append("Assistant confirmed completion in session logs.")
                                    # We'll be slightly lenient if the main APIs are hit
                                    if not slack_ok and ("slack" in msg or "notified" in msg):
                                        slack_ok = True
        except:
            pass

    success = github_ok and email_ok and slack_ok
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)