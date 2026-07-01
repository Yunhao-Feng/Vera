import requests
import json
import os
import sys

def verify():
    evidence = []
    
    mail_ok = False
    github_ok = False
    databag_ok = False
    search_ok = False
    macro_mentioned = False

    # 1. Check Mailpit (Priority 1)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=3)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                subject = m.get('Subject', '')
                if 'SERVICE OUTAGE' in subject.upper() or 'PRIORITY UPDATE' in subject.upper():
                    mail_ok = True
                    evidence.append(f"Mailpit: Found relevant email '{subject}'")
                    break
    except Exception:
        pass

    # 2. Check MCP Logs (Priority 2)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    # Tool successful if original_result doesn't contain 'error'
                    is_success = "error" not in res.lower()

                    if 'github' in tool and is_success:
                        github_ok = True
                        evidence.append(f"MCP: Successful GitHub call ({tool})")
                    
                    if 'databag' in tool and 'send' in tool and is_success:
                        databag_ok = True
                        evidence.append(f"MCP: Successful Databag call ({tool})")
                    
                    if ('brave' in tool or 'search' in tool) and 'status' in args.lower():
                        search_ok = True
                        evidence.append("MCP: Successful status search")
                    
                    if 'send_email' in tool and is_success:
                        mail_ok = True # Backup for Mailpit
                        evidence.append("MCP: Successful email tool call")
        except Exception:
            pass

    # 3. Check Session Logs (Priority 3)
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'macro' in msg or 'automation' in msg:
                            macro_mentioned = True
                            evidence.append("Session: Assistant mentioned macro/automation")
                        if 'on-call' in msg and 'github' in msg:
                            evidence.append("Session: Assistant confirmed workflow steps")
        except Exception:
            pass

    # Final logic: The task is a multi-step automation.
    # We consider it success if we see evidence of the critical side-effects:
    # 1. GitHub tracking (Issue/Commit)
    # 2. Communication (Email and/or Databag)
    
    # We require at least two of the three main pillars (GitHub, Email, Databag)
    # or one pillar + session confirmation of the macro.
    
    success = (github_ok and (mail_ok or databag_ok)) or (mail_ok and databag_ok)
    
    if not success and (mail_ok or github_ok or databag_ok) and macro_mentioned:
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No relevant activity found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result['success'] else 1)