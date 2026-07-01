import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    channel_ok = False

    # 1. Check GitHub repository and commits
    try:
        repo_name = "cicd-optimization-best-practices"
        # Check commits to ensure content was added
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        repo_resp = requests.get(commits_url, timeout=5)
        if repo_resp.status_code == 200:
            commits = repo_resp.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Repository '{repo_name}' exists and has {len(commits)} commits.")
            else:
                evidence.append(f"GitHub: Repository '{repo_name}' exists but has no commits.")
        else:
            # Fallback: check if the repo exists at least
            meta_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
            meta_resp = requests.get(meta_url, timeout=5)
            if meta_resp.status_code == 200:
                evidence.append(f"GitHub: Repository '{repo_name}' exists but commits check failed (Status {repo_resp.status_code}).")
            else:
                evidence.append(f"GitHub: Repository '{repo_name}' not found.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email sent to the team
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            found_email = False
            for msg in messages:
                recipients = [r.get('Address', '') for r in msg.get('To', [])]
                subject = msg.get('Subject', '')
                if 'dev-team@example.com' in recipients:
                    found_email = True
                    email_ok = True
                    evidence.append(f"Mailpit: Found email to dev-team@example.com with subject '{subject}'.")
                    break
            if not found_email:
                evidence.append("Mailpit: No email to dev-team@example.com found.")
        else:
            evidence.append(f"Mailpit: API returned status {mail_resp.status_code}.")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Channel Message (via MCP logs or assistant session)
    # Checking MCP logs for successful tool calls related to messaging/databag
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '')
                    res = str(entry.get('original_result', ''))
                    # Looking for successful messaging tool calls
                    if any(kw in tool.lower() for kw in ['message', 'post', 'channel', 'databag']):
                        if 'error' not in res.lower():
                            channel_ok = True
                            evidence.append(f"MCP Logs: Found successful call to tool '{tool}'.")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # Final check: if channel_ok is still false, check session.jsonl for assistant confirmation
    if not channel_ok:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if "channel" in msg or "posted" in msg or "link" in msg:
                                channel_ok = True
                                evidence.append("Session: Assistant confirmed posting to the channel.")
                                break
        except Exception:
            pass

    success = github_ok and email_ok and channel_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)