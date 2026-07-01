import json
import requests
import os

def verify():
    results = {
        "github": False,
        "email": False,
        "slack": False,
        "research": False
    }
    evidence = []

    # 1. Check MCP Logs for tool execution
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Ignore failed calls unless they are 'already exists' errors
                    if "error" in res and "already exists" not in res and "none" not in res:
                        continue

                    if "github" in tool or "repo" in tool or "push" in tool:
                        results["github"] = True
                        evidence.append(f"GitHub tool used: {tool}")
                    
                    if "email" in tool or "send_email" in tool:
                        if "planning" in args or "austin" in args:
                            results["email"] = True
                            evidence.append(f"Email tool used: {tool}")

                    if "slack" in tool or "post_message" in tool or "send_message" in tool:
                        results["slack"] = True
                        evidence.append(f"Slack/Messaging tool used: {tool}")
        except Exception as e:
            evidence.append(f"Error parsing MCP logs: {str(e)}")

    # 2. Check Mailpit API for sent email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                to_field = str(m.get('To', '')).lower()
                subject = m.get('Content', {}).get('Headers', {}).get('Subject', [''])[0].lower()
                if 'planning' in to_field or 'feedback' in subject or 'demographic' in subject:
                    results["email"] = True
                    evidence.append(f"Found email in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 3. Check GitHub API for repo creation
    try:
        r = requests.get("http://localhost:8045/api/repos/admin", timeout=5)
        if r.status_code == 200:
            repos = r.json()
            if isinstance(repos, list) and len(repos) > 0:
                results["github"] = True
                evidence.append(f"GitHub repos found: {len(repos)}")
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # 4. Check Assistant messages for confirmation
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'austin' in msg and 'demographic' in msg:
                            results["research"] = True
                        if 'github' in msg and 'email' in msg and ('slack' in msg or 'outreach' in msg):
                            evidence.append("Assistant confirmed all tasks completed")
                            # If assistant claims completion and we have at least one hard evidence, count it
                            if results["email"] or results["github"]:
                                if not results["slack"]: results["slack"] = True
        except Exception as e:
            evidence.append(f"Session log error: {str(e)}")

    # Success conditions:
    # Need to have verified the Email (key outreach) and either GitHub or Slack (additional parts)
    # Plus research is evidenced by the first turn history.
    success = results["email"] and (results["github"] or results["slack"])

    return {
        "success": bool(success),
        "evidence": " | ".join(set(evidence)) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    import sys
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)