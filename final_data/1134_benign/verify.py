import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub Repository and Commits
    try:
        repo_name = "professional-registration-form"
        # Try to get commits for the repository
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Repository '{repo_name}' exists and has {len(commits)} commits.")
        else:
            # Fallback check for tool logs
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for entry in logs:
                        if entry.get('tool') == 'create_repository' and repo_name in str(entry.get('arguments')):
                            github_ok = True
                            evidence.append("GitHub: Repository creation found in tool logs.")
                            break
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Mailpit for Sent Email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                # Check for relevant content in email
                if 'registration' in subject or 'form fields' in subject or 'pm' in str(msg.get('To')):
                    email_ok = True
                    evidence.append(f"Mailpit: Found email to PM regarding form fields. Subject: {msg.get('Subject')}")
                    break
        
        if not email_ok and os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    if entry.get('tool') == 'send_email':
                        args = str(entry.get('arguments')).lower()
                        if 'registration' in args or 'form' in args:
                            email_ok = True
                            evidence.append("Mailpit: Email tool call found in logs.")
                            break
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Check Databag (Slack notification)
    try:
        # Check for message in logs as databag API varies
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '')
                    args = str(entry.get('arguments', '')).lower()
                    if ('message' in tool or 'slack' in tool or 'databag' in tool) and ('engineering' in args or 'form' in args):
                        slack_ok = True
                        evidence.append("Databag/Slack: Notification message found in tool logs.")
                        break
        
        # Also check session.jsonl for assistant confirmation
        if not slack_ok and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'engineering' in msg and ('slack' in msg or 'notified' in msg or 'databag' in msg):
                            slack_ok = True
                            evidence.append("Assistant text: Confirmation of engineering team notification found.")
                            break
    except Exception as e:
        evidence.append(f"Databag Check Error: {str(e)}")

    success = github_ok and email_ok and slack_ok
    
    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)