import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    mail_ok = False
    slack_ok = False

    # 1. Check GitHub for the 'feature-alpha' repository
    try:
        response = requests.get("http://localhost:8045/api/repos/admin/feature-alpha", timeout=5)
        if response.status_code == 200:
            github_ok = True
            evidence.append("Repository 'feature-alpha' exists on GitHub.")
            
            # Check for commits or files in the repo
            commits_res = requests.get("http://localhost:8045/api/repos/admin/feature-alpha/commits", timeout=5)
            if commits_res.status_code == 200 and len(commits_res.json()) > 0:
                evidence.append("Found commits in 'feature-alpha'.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email to the project manager
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                # Check for relevant keywords in subject or snippet
                if 'feature-alpha' in subject or 'feature-alpha' in snippet or 'repository' in subject:
                    mail_ok = True
                    evidence.append(f"Found relevant email in Mailpit: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for confirmation of tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    if 'error' in res.lower():
                        continue
                    
                    if 'github' in tool and 'feature-alpha' in args:
                        github_ok = True
                        evidence.append(f"MCP log shows successful GitHub tool call: {tool}")
                    
                    if 'databag' in tool and 'send' in tool:
                        slack_ok = True
                        evidence.append(f"MCP log shows successful Databag message: {tool}")
                    
                    if 'mail' in tool and 'send' in tool:
                        mail_ok = True
                        evidence.append(f"MCP log shows successful Email tool call: {tool}")
    except Exception as e:
        evidence.append(f"Log parsing failed: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'sent' in msg and ('email' in msg or 'slack' in msg or 'databag' in msg):
                            if 'feature-alpha' in msg:
                                evidence.append("Assistant confirmed delivery in session logs.")
                                # We don't set success based solely on text, but it adds weight
    except Exception:
        pass

    # The task is complete if the repo was handled and the communications were sent.
    # We require at least repo creation/config + one form of notification evidence.
    success = github_ok and (mail_ok or slack_ok)
    
    return {
        "success": bool(success),
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)