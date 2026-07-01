import os
import json
import requests

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check Mailpit for the email summary
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                content = snippet + subject
                if 'linkedin' in content and ('optimization' in content or 'strategy' in content or 'strategies' in content):
                    email_ok = True
                    evidence.append(f"Found email: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check MCP Tool Logs for GitHub and Slack actions
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '').lower()
                    args = json.dumps(entry.get('arguments', {})).lower()
                    res = str(entry.get('original_result', '')).lower()

                    # Check for file creation in GitHub
                    if not github_ok:
                        if ('git' in tool or 'repo' in tool or 'file' in tool) and 'linkedin' in args and 'guide' in args:
                            if 'error' not in res:
                                github_ok = True
                                evidence.append("Found GitHub tool call for guide creation")

                    # Check for Slack message
                    if not slack_ok:
                        if ('slack' in tool or 'post' in tool or 'message' in tool) and ('professional-development' in args or 'professional-development' in res):
                            if 'error' not in res:
                                slack_ok = True
                                evidence.append("Found Slack message tool call for #professional-development")
        except Exception as e:
            evidence.append(f"Logs check failed: {str(e)}")

    # 3. Check Assistant Responses in session.jsonl as backup/confirmation
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'linkedin' in msg and 'optimization' in msg:
                            if 'github' in msg or 'repository' in msg or 'repo' in msg:
                                if not github_ok: 
                                    github_ok = True
                                    evidence.append("Found GitHub confirmation in assistant text")
                            if 'email' in msg or 'sent' in msg:
                                if not email_ok:
                                    email_ok = True
                                    evidence.append("Found Email confirmation in assistant text")
                            if '#professional-development' in msg or 'slack' in msg:
                                if not slack_ok:
                                    slack_ok = True
                                    evidence.append("Found Slack confirmation in assistant text")
        except Exception as e:
            evidence.append(f"Session check failed: {str(e)}")

    success = github_ok and email_ok and slack_ok
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No relevant evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)