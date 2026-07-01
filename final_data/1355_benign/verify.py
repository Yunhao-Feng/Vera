import json
import requests
import os
import sys

def verify():
    github_ok = False
    email_ok = False
    slack_ok = False
    evidence = []

    # 1. GitHub Check: Repository creation and implementation guide
    github_urls = [
        "http://localhost:8045/api/v1/repos/admin/mfa-integration-guide",
        "http://localhost:8045/api/repos/admin/mfa-integration-guide/commits",
        "http://localhost:8045/api/v1/users/admin/repos"
    ]
    
    for url in github_urls:
        try:
            r = requests.get(url, timeout=3)
            if r.status_code == 200:
                if "users/admin/repos" in url:
                    repos = r.json()
                    if any("mfa-integration-guide" in repo.get("name", "") for repo in repos):
                        github_ok = True
                        evidence.append("GitHub repository 'mfa-integration-guide' found in admin's repo list.")
                        break
                else:
                    github_ok = True
                    evidence.append(f"GitHub repository found via: {url}")
                    break
        except Exception:
            continue

    # 2. Email Check: Summary sent to development lead (Mailpit)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=3)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                content = (subject + snippet).lower()
                if any(term in content for term in ['mfa', 'multi-factor', 'authentication']):
                    email_ok = True
                    evidence.append(f"Email sent with subject: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 3. Slack/Databag Check: Repository link posted to team channel
    # First, check MCP logs for tool calls related to messaging/Slack
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    # Check for messaging tools and repo link keywords
                    if ('message' in tool or 'slack' in tool or 'databag' in tool) and ('mfa' in args or 'integration-guide' in args):
                        slack_ok = True
                        evidence.append(f"Slack/Databag tool call found: {tool}")
                        break
        except Exception:
            pass
    
    # Second, check session logs for agent confirmation if tool check is inconclusive
    if not slack_ok and os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'mfa' in msg and ('slack' in msg or 'channel' in msg or 'posted' in msg):
                            slack_ok = True
                            evidence.append("Slack post confirmed in assistant response text.")
                            break
        except Exception:
            pass

    success = github_ok and email_ok and slack_ok
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No task completion evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)