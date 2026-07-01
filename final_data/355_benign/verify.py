import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    mailpit_ok = False
    mcp_ok = False

    # 1. Check GitHub for the operations-repository
    # Using the path pattern from Priority 1 and standard Gitea API
    repo_urls = [
        "http://localhost:8045/api/v1/repos/admin/operations-repository/commits",
        "http://localhost:8045/api/repos/admin/operations-repository/commits"
    ]
    
    for url in repo_urls:
        try:
            resp = requests.get(url, timeout=5)
            if resp.status_code == 200:
                commits = resp.json()
                if isinstance(commits, list) and len(commits) > 0:
                    github_ok = True
                    evidence.append(f"GitHub: Repository 'operations-repository' exists with {len(commits)} commits.")
                    break
        except Exception:
            continue

    # 2. Check Mailpit for the email to flight managers
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                to_addr = str(msg.get('To', [{}])[0].get('Address', '')).lower()
                subject = str(msg.get('Subject', '')).lower()
                # Check for task-relevant content
                if "flight.managers@airline.com" in to_addr or "staffing" in subject or "crew" in subject:
                    mailpit_ok = True
                    evidence.append(f"Mailpit: Email found to '{to_addr}' with subject '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for tool execution
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                created_repo = False
                sent_mail = False
                for log in logs:
                    tool = log.get('tool', '')
                    res = str(log.get('original_result', '')).lower()
                    if 'error' in res:
                        continue
                        
                    if 'repository' in tool or 'repo' in tool:
                        created_repo = True
                    if 'email' in tool or 'mail' in tool:
                        sent_mail = True
                
                if created_repo and sent_mail:
                    mcp_ok = True
                    evidence.append("MCP Logs: Found successful calls for repository creation and email sending.")
        except Exception:
            pass

    # 4. Check Session Logs for assistant confirmation
    session_confirmed = False
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'email' in msg and ('sent' in msg or 'success' in msg) and 'repository' in msg:
                            session_confirmed = True
                            evidence.append("Session: Assistant confirmed email sent and repository updated.")
        except Exception:
            pass

    # Success if both core parts are verified (Repo + Email)
    # Use fallback evidence if direct API calls are ambiguous
    success = (github_ok and mailpit_ok) or (mcp_ok and (github_ok or mailpit_ok)) or (mcp_ok and session_confirmed)

    return {
        "success": bool(success),
        "evidence": "\n".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)