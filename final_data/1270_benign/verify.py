import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False
    
    # 1. Check MCP tool call logs (Priority 2)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    result = str(log.get('original_result', '')).lower()
                    
                    # Ignore failed calls unless they report "already exists"
                    if 'error' in result and 'already exists' not in result:
                        continue
                    
                    # Benchmarks search / reports access (Evidence only)
                    if 'search' in tool:
                        evidence.append(f"Search performed: {tool}")
                    if 'github_get_file' in tool or 'github_get_content' in tool:
                        if 'archive' in args or 'report' in args:
                            evidence.append("Accessed archive/reports")
                    
                    # Deliverable: GitHub summary in new repo
                    if 'github' in tool and ('create' in tool or 'write' in tool or 'push' in tool):
                        github_ok = True
                        evidence.append(f"GitHub deliverable detected: {tool}")
                    
                    # Deliverable: Email notification
                    if 'email' in tool and 'send' in tool:
                        email_ok = True
                        evidence.append("Email sent via tool")
                        
                    # Deliverable: Slack notification
                    if ('slack' in tool or 'channel' in tool or 'message' in tool) and ('send' in tool or 'post' in tool):
                        slack_ok = True
                        evidence.append(f"Slack/Channel message sent via tool: {tool}")
        except Exception as e:
            evidence.append(f"Error reading logs: {str(e)}")

    # 2. Check Mailpit API for sent emails (Priority 1)
    try:
        r = requests.get('http://localhost:8025/api/v1/messages', timeout=2)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                subject = m.get('Subject', '').lower()
                # Check for relevant keywords in the subject
                if any(k in subject for k in ['strategy', 'planning', 'renewable', 'summary']):
                    email_ok = True
                    evidence.append(f"Email verified in Mailpit: {m.get('Subject')}")
                    break
    except Exception:
        pass

    # 3. Check Assistant Messages for confirmation (Priority 3)
    if not (github_ok and email_ok and slack_ok):
        if os.path.exists('session.jsonl'):
            try:
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if ('sent' in msg or 'notified' in msg or 'created' in msg or 'completed' in msg):
                                if 'email' in msg: email_ok = True
                                if 'slack' in msg or 'message' in msg: slack_ok = True
                                if 'github' in msg or 'summary' in msg or 'repo' in msg: github_ok = True
                                evidence.append("Confirmation found in assistant text")
            except Exception:
                pass

    # Final success criteria: all deliverables must be accounted for
    success = bool(github_ok and email_ok and slack_ok)
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No completion evidence found"
    }

if __name__ == "__main__":
    import sys
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)