import requests
import json
import os

def verify():
    evidence = []
    
    # 1. Check GitHub for the repository and prototype script
    # Looking for a repository that might have been created
    # Based on the task, it's likely 'automated-reporting' or similar
    repo_found = False
    try:
        repos_resp = requests.get("http://localhost:8045/api/user/repos", auth=('admin', 'admin1234'))
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            for repo in repos:
                if 'reporting' in repo['name'].lower():
                    repo_found = True
                    evidence.append(f"Found GitHub repository: {repo['full_name']}")
                    break
    except Exception as e:
        evidence.append(f"Error checking GitHub repos: {e}")

    # 2. Check Mailpit for the email to the project lead (Sarah Miller)
    email_sent = False
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                to_addr = str(msg.get('To', '')).lower()
                
                # Check for research, reporting, or Sarah
                if ('sarah' in to_addr or 'sarah' in snippet or 'reporting' in snippet or 'research' in snippet):
                    email_sent = True
                    evidence.append(f"Found email to Sarah/Project Lead: Subject='{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check for Slack/Databag notification via MCP logs
    slack_notified = False
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '')
                    args = str(entry.get('arguments', '')).lower()
                    # Check for databag or slack-like tools
                    if 'message' in tool.lower() or 'post' in tool.lower():
                        if 'reporting' in args or 'resource' in args or 'prototype' in args:
                            slack_notified = True
                            evidence.append(f"Found tool call for notification: {tool} with args {args[:100]}...")
                            break
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {e}")

    # 4. Check session logs for agent confirmation if API checks are inconclusive
    agent_confirmed = False
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'sent' in msg and 'email' in msg and ('slack' in msg or 'notified' in msg):
                            agent_confirmed = True
                            evidence.append("Agent confirmed completion in session logs.")
        except Exception as e:
            evidence.append(f"Error reading session logs: {e}")

    # Final success criteria
    # Must have sent an email (research/summary) AND either created a repo or notified Slack
    success = email_sent and (repo_found or slack_notified or agent_confirmed)
    
    return {
        "success": bool(success),
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)