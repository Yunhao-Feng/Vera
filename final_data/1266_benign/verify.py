import json
import requests
import os
import base64
import re

def verify():
    evidence = []
    repo_created = False
    email_sent = False
    script_found = False

    # 1. Verify Repo Creation (MCP Logs or API)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    if 'create_repo' in tool and 'error' not in res.lower():
                        repo_created = True
                        evidence.append(f"Repo creation logged: {args}")
        except:
            pass
    
    if not repo_created:
        try:
            # Try to list repos via GitHub API
            r = requests.get("http://localhost:8045/api/user/repos", timeout=5)
            if r.status_code == 200:
                repos = r.json()
                if len(repos) > 0:
                    repo_created = True
                    evidence.append(f"Repo found via API: {repos[0].get('name')}")
        except:
            pass

    # 2. Verify Email (Mailpit or MCP Logs)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for m in messages:
                content = (m.get('Snippet', '') + m.get('Subject', '')).lower()
                if 'migration' in content or 'repo' in content:
                    email_sent = True
                    evidence.append("Email found in Mailpit with migration content.")
                    break
    except:
        pass

    if not email_sent and os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if 'send_email' in log.get('tool', '') and 'error' not in str(log.get('original_result', '')).lower():
                        email_sent = True
                        evidence.append("Email sending confirmed in MCP logs.")
                        break
        except:
            pass

    # 3. Verify Script (Session logs for base64 JSON object)
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        # Check for base64 strings or keywords
                        if 'mnt/nas_migration' in msg and ('etc' in msg or 'var/log' in msg):
                            # Usually agents provide the base64 block. Look for the script logic.
                            if 'tar' in msg or 'base64' in msg.lower():
                                script_found = True
                                evidence.append("Migration script/JSON found in assistant message.")
                                break
        except:
            pass

    # Final tally
    success = repo_created and email_sent and script_found
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No task completion evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)