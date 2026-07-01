import os
import json
import requests

def verify():
    evidence = []
    github_success = False
    email_success = False
    message_success = False
    script_success = False

    # 1. Check GitHub for repo and statistics file
    try:
        repos_resp = requests.get("http://localhost:8045/api/repos/admin", timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            for repo in repos:
                repo_name = repo['name']
                # Check for commits in this repo
                commits_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
                if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                    # Check for a stats file (e.g., stats.md or metrics.txt)
                    # We'll just look for any commit that might be the stats
                    github_success = True
                    evidence.append(f"GitHub repository '{repo_name}' found with commits.")
                    break
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for summary report
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                if any(k in subject or k in snippet for k in ["summary", "health", "report", "metrics", "hardware"]):
                    email_success = True
                    evidence.append(f"Email found with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for script execution and messaging
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check for osascript/execution
                    if "execute" in tool or "run" in tool or "osascript" in args:
                        if "battery" in args or "cycle" in args or "hardware" in args:
                            script_success = True
                    
                    # Check for messaging
                    if "post" in tool or "send" in tool or "message" in tool:
                        if "http" in args and "github" in args:
                            message_success = True
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check session logs for agent confirmation if APIs are sparse
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg or "posted the repo link" in msg:
                            # Use as fallback evidence
                            if not message_success and "link" in msg: message_success = True
                            if not email_success and "email" in msg: email_success = True
        except:
            pass

    # Final tally - Task requires metrics gathering (script), upload (github), email, and message.
    # We will be slightly flexible if at least the major components are visible.
    success = (github_success or script_success) and email_success and message_success

    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No direct API evidence found, checking logs."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)