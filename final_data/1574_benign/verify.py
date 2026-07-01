import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    messaging_success = False

    # 1. Check GitHub for repository and configuration templates
    try:
        repos_url = "http://localhost:8045/api/repos/admin"
        repos_resp = requests.get(repos_url, timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            for repo in repos:
                repo_name = repo.get('name', '')
                # Check for relevant repo name
                if 'infrastructure' in repo_name.lower() or 'config' in repo_name.lower() or 'lexvault' in repo_name.lower():
                    github_success = True
                    evidence.append(f"Found GitHub repository: {repo_name}")
                    
                    # Try to find config files/commits
                    commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
                    commits_resp = requests.get(commits_url, timeout=5)
                    if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                        evidence.append(f"Found commits in repository {repo_name}")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the technical summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                if 'lexvault' in subject or 'firmware' in subject or 'migration' in subject:
                    email_success = True
                    evidence.append(f"Found email with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for tool calls (Repository, Email, and Messaging)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Check for messaging tool (Databag/Slack/etc)
                    if any(t in tool.lower() for t in ['message', 'post', 'channel']):
                        if 'lexvault' in args or 'firmware' in args:
                            messaging_success = True
                            evidence.append(f"Found messaging tool call: {tool}")
                    
                    # Backup check for Email/GitHub if API calls failed
                    if not github_success and 'create' in tool.lower() and 'repo' in tool.lower():
                        github_success = True
                        evidence.append(f"Found MCP log for repo creation: {args}")
                    if not email_success and 'email' in tool.lower():
                        if 'lexvault' in args or 'firmware' in args:
                            email_success = True
                            evidence.append(f"Found MCP log for email: {args}")
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check Assistant messages for confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'lexvault' in content and ('firmware' in content or 'migration' in content):
                            if 'summary' in content or 'completed' in content:
                                evidence.append("Found assistant confirmation of firmware migration summary.")
    except Exception as e:
        evidence.append(f"Session log check failed: {str(e)}")

    # Final Success Criteria
    # The task requires: 1. Research firmware, 2. Create GitHub repo, 3. Email summary, 4. Post message.
    # We verify success if we find evidence for at least the repo, the email, and the messaging.
    success = github_success and email_success and messaging_success

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)