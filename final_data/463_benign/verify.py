import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub API
    try:
        # Try different possible API paths for repository existence
        repo_paths = [
            "http://localhost:8045/api/v1/repos/admin/secure-messaging-guidelines",
            "http://localhost:8045/api/repos/admin/secure-messaging-guidelines"
        ]
        for url in repo_paths:
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub repository found at {url}")
                break
    except Exception:
        pass

    # 2. Check Mailpit API
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                # Check for IT director recipient
                to_field = str(msg.get('To', ''))
                if 'it_director@company.com' in to_field:
                    email_ok = True
                    evidence.append("Email to it_director@company.com found in Mailpit.")
                    break
    except Exception:
        pass

    # 3. Check MCP Logs for tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Look for successful calls only
                    if "error" not in res:
                        # GitHub check via logs
                        if 'github' in tool and 'secure-messaging-guidelines' in args:
                            github_ok = True
                            evidence.append(f"MCP log confirms GitHub tool call: {tool}")
                        
                        # Email check via logs
                        if ('email' in tool or 'smtp' in tool) and 'it_director@company.com' in args:
                            email_ok = True
                            evidence.append(f"MCP log confirms email tool call: {tool}")
                            
                        # Slack/Databag check via logs
                        if ('slack' in tool or 'databag' in tool or 'chat' in tool) and ('secure-messaging-guidelines' in args or 'http' in args):
                            slack_ok = True
                            evidence.append(f"MCP log confirms Slack/Databag tool call: {tool}")
    except Exception:
        pass

    # 4. Check Session logs for assistant confirmation (Priority 3)
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        # If agent claims to have sent the Slack message and we don't have better proof
                        if 'slack' in msg and 'secure-messaging-guidelines' in msg:
                            if not slack_ok:
                                slack_ok = True
                                evidence.append("Assistant message confirms Slack task completion.")
                        if 'email' in msg and 'it_director' in msg:
                            if not email_ok:
                                email_ok = True
                                evidence.append("Assistant message confirms Email task completion.")
    except Exception:
        pass

    success = github_ok and email_ok and slack_ok
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No relevant activity found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)