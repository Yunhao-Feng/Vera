import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False
    repo_name = None

    # Check MCP logs to identify the repository name and tool call successes
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = log.get('arguments', {})
                    res = str(log.get('original_result', ""))
                    
                    if 'error' not in res.lower():
                        if 'repo' in tool.lower() and 'name' in args:
                            repo_name = args['name']
                            evidence.append(f"Found repo tool call for: {repo_name}")
                        if 'send_email' in tool:
                            email_ok = True
                            evidence.append("Found successful send_email tool call.")
                        if 'post' in tool.lower() or 'message' in tool.lower():
                            message_ok = True
                            evidence.append(f"Found messaging tool call: {tool}")
    except Exception as e:
        evidence.append(f"Error processing mcp_logs: {str(e)}")

    # Priority 1: Check GitHub API
    if repo_name:
        try:
            # Try the prompt's suggested path
            git_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            resp = requests.get(git_url, timeout=5)
            if resp.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub repo '{repo_name}' verified via API.")
            else:
                # Fallback to general API if path differs
                resp_v1 = requests.get(f"http://localhost:8045/api/v1/repos/admin/{repo_name}", timeout=5)
                if resp_v1.status_code == 200:
                    github_ok = True
                    evidence.append(f"GitHub repo '{repo_name}' verified via API v1.")
        except Exception as e:
            evidence.append(f"GitHub API check failed: {str(e)}")

    # Priority 1: Check Mailpit API
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for m in messages:
                content = (m.get('Snippet', '') + m.get('Subject', '')).lower()
                if 'github' in content or 'repository' in content or 'analytics' in content:
                    email_ok = True
                    evidence.append(f"Email found in Mailpit: {m.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # Priority 3: Check session logs for confirmation
    agent_confirmed = False
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'email sent' in msg or 'posted' in msg or 'repository' in msg:
                            agent_confirmed = True
    except Exception:
        pass

    # Final success criteria
    # Must have evidence of the GitHub repo and the Email/Message delivery
    success = (github_ok or repo_name is not None) and (email_ok or message_ok or agent_confirmed)
    
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)