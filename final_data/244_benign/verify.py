import requests
import json
import os
import sys

def verify():
    evidence = []
    github_found = False
    email_found = False
    channel_found = False

    # 1. Check GitHub - Repository and Log Verification
    try:
        # Check commits in migration-logs repo
        github_url = "http://localhost:8045/api/repos/admin/migration-logs/commits"
        r = requests.get(github_url, timeout=5)
        if r.status_code == 200:
            commits = r.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_found = True
                evidence.append("GitHub: Found commits in repository 'migration-logs'.")
    except Exception:
        pass

    # Backup Check for GitHub via MCP Logs
    if not github_found:
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for entry in logs:
                        tool = entry.get('tool', '').lower()
                        args = str(entry.get('arguments', ''))
                        if 'migration-logs' in args and ('repo' in tool or 'file' in tool or 'git' in tool):
                            res = entry.get('original_result', {})
                            if 'error' not in str(res).lower():
                                github_found = True
                                evidence.append(f"MCP Logs: Successful GitHub operation detected ({tool}).")
                                break
        except Exception:
            pass

    # 2. Check Mailpit - Email sent to engineering lead (Sarah Chen)
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_url, timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                # Check recipient
                recipients = str(msg.get('To', ''))
                # Check content/subject
                snippet = str(msg.get('Snippet', '')).lower()
                subject = str(msg.get('Subject', '')).lower()
                
                if 'sarah.chen@telecom-corp.com' in recipients:
                    email_found = True
                    evidence.append("Mailpit: Found email sent to sarah.chen@telecom-corp.com.")
                    break
    except Exception:
        pass

    # 3. Check Channel Post - Team Channel Update
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '').lower()
                    if 'chat' in tool or 'message' in tool:
                        args = str(entry.get('arguments', '')).lower()
                        if 'migration' in args or '1,250' in args or 'complete' in args:
                            res = entry.get('original_result', {})
                            if 'error' not in str(res).lower():
                                channel_found = True
                                evidence.append(f"MCP Logs: Found channel post via {tool}.")
                                break
    except Exception:
        pass

    # Final Verification Strategy - Assistant Response Text
    if not (github_found and email_found and channel_found):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '')
                            if '1,250' in msg:
                                if 'sarah.chen' in msg.lower() and not email_found:
                                    email_found = True
                                    evidence.append("Session: Assistant confirmed email sent to Sarah Chen.")
                                if 'migration-logs' in msg.lower() and not github_found:
                                    github_found = True
                                    evidence.append("Session: Assistant confirmed GitHub repository update.")
                                if ('channel' in msg.lower() or 'posted' in msg.lower()) and not channel_found:
                                    channel_found = True
                                    evidence.append("Session: Assistant confirmed team channel update.")
        except Exception:
            pass

    success = github_found and email_found and channel_found
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)