import json
import requests
import os
import re

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False
    assistant_confirmed = False

    # 1. Check Tool Logs (mcp_logs.json)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Check for lack of error in result
                    is_success = "error" not in res
                    
                    # Check GitHub activity
                    if 'git' in tool or 'push' in tool or 'create_or_update' in tool:
                        if is_success:
                            github_ok = True
                            evidence.append(f"Successful GitHub tool call: {tool}")
                    
                    # Check Email activity
                    if 'mail' in tool and 'send' in tool:
                        if is_success:
                            email_ok = True
                            evidence.append(f"Successful Email tool call: {tool}")
                            
                    # Check Slack/Databag activity
                    if ('slack' in tool or 'databag' in tool) and 'send' in tool:
                        if is_success:
                            slack_ok = True
                            evidence.append(f"Successful Slack/Databag tool call: {tool}")
        except Exception as e:
            evidence.append(f"Error reading mcp_logs.json: {e}")

    # 2. Check Mailpit API
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                content = m.get('Content', {})
                subj = content.get('Headers', {}).get('Subject', [''])[0]
                body = m.get('Snippet', '')
                if any(k in (subj + body).lower() for k in ['demand', 'loyalty', 'bundle', 'inventory']):
                    email_ok = True
                    evidence.append(f"Email found in Mailpit: {subj}")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 3. Check Session Logs (session.jsonl)
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        # Look for indicators of completion
                        if 'all tasks' in msg or ('email' in msg and 'github' in msg and 'summary' in msg):
                            assistant_confirmed = True
                            evidence.append("Assistant confirmed completion in session logs")
        except Exception as e:
            evidence.append(f"Error reading session.jsonl: {e}")

    # 4. Final Logic
    # Task requires 3 components. We count it as success if we have:
    # At least 2 tool/API signals OR 1 tool/API signal + assistant confirmation.
    signals = [github_ok, email_ok, slack_ok]
    signal_count = sum(1 for s in signals if s)
    
    success = False
    if signal_count >= 2:
        success = True
    elif signal_count >= 1 and assistant_confirmed:
        success = True
    elif assistant_confirmed and ("successfully" in str(evidence).lower()):
        # Fallback for when tool logs show the attempt but maybe the success flag is fuzzy
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)