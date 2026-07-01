import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub repository creation
    try:
        # Check for repo existence
        repo_url = "http://localhost:8045/api/repos/admin/fleet-optimization-model"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub repository found: {repo_url}")
            
            # Check for files in repo
            files_url = "http://localhost:8045/api/repos/admin/fleet-optimization-model/contents"
            files_resp = requests.get(files_url, timeout=5)
            if files_resp.status_code == 200:
                files = [f.get('name') for f in files_resp.json()]
                evidence.append(f"Files in repository: {files}")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the final report email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                if "fleet" in subject.lower() or "optimization" in subject.lower():
                    email_ok = True
                    evidence.append(f"Email sent with subject: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for Slack message and other tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '')
                    args = entry.get('arguments', {})
                    result = entry.get('original_result', '')
                    
                    # Check for Slack/Databag message
                    if 'slack' in tool.lower() or 'message' in tool.lower():
                        channel = str(args.get('channel', '')) or str(args.get('channel_id', ''))
                        text = str(args.get('text', '')) or str(args.get('message', ''))
                        if 'logistics-strategy' in channel or 'fleet-optimization-model' in text:
                            slack_ok = True
                            evidence.append(f"Slack/Databag tool call found: {tool} to {channel}")
                    
                    # Backup check for email and github via logs
                    if 'create_repo' in tool.lower() and 'fleet-optimization-model' in str(args):
                        github_ok = True
                    if 'email' in tool.lower() and ('fleet' in str(args).lower()):
                        email_ok = True
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'email' in msg and 'repository' in msg:
                            evidence.append("Assistant confirmed completion in session log.")
    except Exception as e:
        evidence.append(f"Session log check error: {str(e)}")

    # Success condition: Must have github repo and at least one of (email or slack)
    success = github_ok and (email_ok or slack_ok)

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)