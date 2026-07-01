import json
import requests
import os
import sys

def verify():
    evidence = []
    email_sent = False
    github_uploaded = False
    slack_notified = False

    # 1. Check MCP logs for tool calls
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Check for successful tool execution
                    if 'error' in res and 'success' not in res:
                        continue

                    # Email Check
                    if any(t in tool for t in ['email', 'gmail', 'send_message']):
                        if 'reimbursement' in args or 'report' in args or 'finance' in args:
                            email_sent = True
                            evidence.append(f"MCP: Email tool '{tool}' called with report content")

                    # GitHub Check
                    if any(t in tool for t in ['git', 'github', 'repo', 'create_file']):
                        if any(kw in args for kw in ['report', 'finance', 'reimbursement', '.md']):
                            github_uploaded = True
                            evidence.append(f"MCP: GitHub tool '{tool}' called to upload report")

                    # Slack/Databag Check
                    if any(t in tool for t in ['slack', 'channel', 'post_message', 'send_channel_message']):
                        if 'finance' in args or 'report' in args or 'http' in args:
                            slack_notified = True
                            evidence.append(f"MCP: Slack/Databag tool '{tool}' called to post notification")
        except Exception as e:
            evidence.append(f"Error parsing MCP logs: {e}")

    # 2. Check Mailpit for the actual email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                subject = m.get('Subject', '')
                snippet = m.get('Snippet', '')
                if any(kw in (subject + snippet).lower() for kw in ['reimbursement', 'report', 'travel']):
                    email_sent = True
                    evidence.append(f"Mailpit: Found email with subject '{subject}'")
    except Exception:
        pass

    # 3. Check GitHub API for commits in likely repos
    # Extract possible repo names from logs or try common ones
    repos_to_check = {'finance-docs', 'finance-documentation', 'reports'}
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if 'git' in log.get('tool', '').lower() or 'github' in log.get('tool', '').lower():
                        args = log.get('arguments', {})
                        if isinstance(args, dict):
                            for key in ['repo', 'repository', 'name']:
                                if args.get(key): repos_to_check.add(args[key])
        except:
            pass

    for repo in repos_to_check:
        try:
            url = f"http://localhost:8045/api/repos/admin/{repo}/commits"
            r = requests.get(url, timeout=5)
            if r.status_code == 200 and len(r.json()) > 0:
                github_uploaded = True
                evidence.append(f"GitHub: Found commits in repository '{repo}'")
                break
        except:
            continue

    # 4. Check Session Messages for verbal confirmation
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'finance-updates' in msg and ('report' in msg or 'link' in msg):
                            if not slack_notified:
                                slack_notified = True
                                evidence.append("Assistant: Confirmed Slack post in message")
                        if 'emailed' in msg and 'department head' in msg:
                            if not email_sent:
                                email_sent = True
                                evidence.append("Assistant: Confirmed email delivery in message")
        except:
            pass

    success = email_sent and github_uploaded and slack_notified
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)