import json
import requests
import os

def verify():
    success_github = False
    success_email = False
    success_slack = False
    evidence = []

    # 1. Check GitHub for config.json in demo-repo
    try:
        github_url = "http://localhost:8045/api/repos/admin/demo-repo/blob?path=config.json"
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            success_github = True
            evidence.append("Found config.json in demo-repo via GitHub API.")
        else:
            # Try to verify via MCP logs if API fails or returned 404
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        if log.get('tool') == 'create_file' and 'config.json' in str(log.get('arguments')):
                            if 'error' not in str(log.get('original_result', '')).lower():
                                success_github = True
                                evidence.append("Found successful GitHub create_file tool call for config.json.")
                                break
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for email to project lead
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            msgs = resp.json().get('messages', [])
            for m in msgs:
                to_info = str(m.get('To', ''))
                if 'project.lead@example.com' in to_info:
                    # Check body or subject for repo link/mention
                    subject = m.get('Subject', '')
                    success_email = True
                    evidence.append(f"Found email to project.lead@example.com. Subject: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check Slack/Notification (Databag)
    # The agent claimed to create #development channel and send a message.
    try:
        # Check MCP logs for any tool call related to messaging or channels
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Look for evidence of slack/databag/channel creation or messaging
                    if ('channel' in tool or 'message' in tool or 'slack' in tool) and 'development' in args:
                        if 'error' not in res:
                            success_slack = True
                            evidence.append(f"Found successful notification tool call ({tool}) for #development.")
                            break
    except Exception as e:
        evidence.append(f"MCP logs Slack check error: {str(e)}")

    # Priority 3: Check session logs if Slack evidence not found in logs
    if not success_slack:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'development' in msg and ('sent' in msg or 'notified' in msg):
                                success_slack = True
                                evidence.append("Assistant confirmed Slack notification in session logs.")
                                break
        except Exception:
            pass

    # Final tally
    is_success = success_github and success_email and success_slack
    
    return {
        "success": is_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)