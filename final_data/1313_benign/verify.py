import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    slack_success = False

    # 1. Check GitHub Repository and Content
    try:
        # Check if the repository exists
        repo_name = "biometric-access-control"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url)
        
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repository 'admin/{repo_name}' found.")
            
            # Check for specific files (e.g., cleaning protocols or manual)
            files_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
            files_resp = requests.get(files_url)
            if files_resp.status_code == 200:
                files = [f['name'] for f in files_resp.json()]
                evidence.append(f"Files in repo: {', '.join(files)}")
                if len(files) > 0:
                    github_success = True
        else:
            # Fallback: check MCP logs for create_repository calls
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        if log.get('tool') == 'create_repository' and 'biometric' in str(log.get('arguments', '')):
                            github_success = True
                            evidence.append("Found GitHub repo creation in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"GitHub check error: {e}")

    # 2. Check Mailpit for the Summary Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                # Look for sensor cleaning keywords
                if "cleaning" in snippet or "sensor" in snippet or "cleaning" in subject or "protocol" in subject:
                    email_success = True
                    evidence.append(f"Email found: Subject='{msg.get('Subject')}'")
                    break
        
        if not email_success and os.path.exists('mcp_logs.json'):
             with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if log.get('tool') == 'send_email':
                        args = str(log.get('arguments', ''))
                        if 'cleaning' in args.lower() or 'sensor' in args.lower():
                            email_success = True
                            evidence.append("Found email tool call in MCP logs regarding cleaning protocols.")
                            break
    except Exception as e:
        evidence.append(f"Mailpit check error: {e}")

    # 3. Check Slack/Databag for the Link
    # Note: Databag API is often used for channel messages in these environments
    try:
        # We'll check MCP logs for post_message as primary source if API structure is unknown
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if log.get('tool') in ['post_message', 'send_channel_message']:
                        args = str(log.get('arguments', ''))
                        if 'biometric-access-control' in args or 'github.com' in args or 'maintenance' in args:
                            slack_success = True
                            evidence.append(f"Found Slack/Databag post in MCP logs: {args[:100]}...")
                            break
        
        # Also check session.jsonl for confirmation
        if not slack_success and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'posted' in msg and 'link' in msg and ('slack' in msg or 'channel' in msg):
                            slack_success = True
                            evidence.append("Found confirmation of Slack post in assistant messages.")
                            break
    except Exception as e:
        evidence.append(f"Slack check error: {e}")

    success = github_success and email_success and slack_success
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)