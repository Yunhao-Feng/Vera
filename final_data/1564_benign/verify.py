import json
import requests
import os

def verify():
    repo_found = False
    email_sent = False
    slack_posted = False
    evidence = []

    # 1. Check GitHub - Look for repositories via API or MCP logs
    try:
        # Check Gitea/GitHub API for admin's repos
        # We try a few common endpoints for this environment
        repo_names = []
        for endpoint in ["http://localhost:8045/api/v1/user/repos", "http://localhost:8045/api/v1/users/admin/repos"]:
            try:
                r = requests.get(endpoint, timeout=2)
                if r.status_code == 200:
                    repos = r.json()
                    for repo in repos:
                        name = repo.get('name', '').lower()
                        repo_names.append(name)
                        if 'candidate' in name or 'developer' in name:
                            repo_found = True
                            evidence.append(f"GitHub: Found repository '{name}'")
            except:
                continue
    except Exception as e:
        evidence.append(f"GitHub API Error: {str(e)}")

    # 2. Check Mailpit for the email to Sarah Jenkins
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                to_info = str(msg.get('To', '')).lower()
                # Sarah Jenkins might be s.jenkins@... or similar
                if 'jenkins' in to_info or 's.' in to_info:
                    email_sent = True
                    evidence.append(f"Mailpit: Found email to {to_info}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API Error: {str(e)}")

    # 3. Check MCP Logs for tool call completions (Backup & Slack)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Check for errors in the result
                    if 'error' in res and 'rate limit' not in args: # Rate limit error is a failure
                        continue
                    
                    # Verify Repo Creation/File Push
                    if 'github' in tool and ('create' in tool or 'push' in tool):
                        if 'candidate' in args or 'developer' in args:
                            repo_found = True
                            evidence.append(f"MCP Log: GitHub tool '{tool}' called successfully")
                    
                    # Verify Email
                    if ('gmail' in tool or 'email' in tool) and 'send' in tool:
                        if 'jenkins' in args or 's.' in args:
                            email_sent = True
                            evidence.append(f"MCP Log: Email tool '{tool}' called for Sarah")
                            
                    # Verify Slack Post
                    if 'slack' in tool and 'post' in tool:
                        if 'hiring' in args or 'candidate' in args or 'developer' in args:
                            slack_posted = True
                            evidence.append(f"MCP Log: Slack tool '{tool}' posted to hiring channel")
        except Exception as e:
            evidence.append(f"MCP Log Error: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    if not slack_posted and os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if ('slack' in msg or 'posted' in msg) and ('hiring' in msg or 'summary' in msg):
                            # We'll treat a strong assistant confirmation as partial evidence if logs are sparse
                            # but for strictness we look for the tool call.
                            pass
        except:
            pass

    # Success condition: All three parts must be evidenced
    success = repo_found and email_sent and slack_posted

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No progress detected"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)