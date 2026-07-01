import os
import json
import requests

def verify():
    github_ok = False
    email_ok = False
    message_ok = False
    evidence = []

    # 1. Check GitHub repository and structure
    try:
        # Check commits for the repo 'project-zenith'
        # The prompt implies the repo was created and structured.
        repo_name = "project-zenith"
        url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            commits = resp.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Found repo '{repo_name}' with {len(commits)} commits.")
        else:
            # Try to list repos if the specific one fails
            resp_repos = requests.get("http://localhost:8045/api/user/repos", timeout=5)
            if resp_repos.status_code == 200:
                repos = [r.get('name') for r in resp_repos.json()]
                evidence.append(f"GitHub: Available repos: {repos}")
    except Exception as e:
        evidence.append(f"GitHub error: {str(e)}")

    # 2. Check Mailpit for email to lead developer
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                # Task mentions summary of changes and project zenith
                if 'zenith' in snippet or 'zenith' in subject or 'directory structure' in snippet:
                    email_ok = True
                    evidence.append(f"Mailpit: Email found with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit error: {str(e)}")

    # 3. Check for messaging channel update
    # We check MCP logs for tool calls related to messaging or the session for assistant confirmation
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', '')).lower()
                    if ('message' in tool or 'post' in tool) and 'zenith' in args:
                        message_ok = True
                        evidence.append(f"MCP Logs: Messaging tool '{tool}' called with Zenith content.")
                        break
    except Exception as e:
        evidence.append(f"MCP Logs error: {str(e)}")

    if not message_ok:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'posted' in msg and ('zenith-dev' in msg or 'channel' in msg):
                                message_ok = True
                                evidence.append("Session: Assistant confirmed posting to channel.")
                                break
        except Exception as e:
            evidence.append(f"Session error: {str(e)}")

    # Final determination
    # Task requires: Repo structure, email, and messaging post.
    success = github_ok and email_ok and message_ok

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)