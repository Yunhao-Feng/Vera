import json
import requests
import os

def verify():
    evidence = []
    email_found = False
    message_found = False
    upload_found = False

    # 1. Check Mailpit for the notification email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                # Check for relevant content in subject or snippet
                content = (msg.get('Subject', '') + msg.get('Snippet', '')).lower()
                if ('record' in content or 'expense' in content) and ('backup' in content or 'archival' in content or 'scheduled' in content):
                    email_found = True
                    evidence.append(f"Email found in Mailpit: {msg.get('Subject')}")
                    break
    except Exception as e:
        pass

    # 2. Check MCP Tool Logs for actions
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = json.dumps(log.get('arguments', {})).lower()
                    result = json.dumps(log.get('original_result', {})).lower()
                    
                    if 'error' not in result:
                        # Check for channel message in #finance-ops
                        if 'finance-ops' in args or ('message' in tool and 'ops' in args):
                            message_found = True
                            evidence.append(f"Tool used for channel message: {tool}")
                        
                        # Check for upload to reimbursement portal or expense list generation
                        if 'reimbursement' in tool or 'upload' in tool or (('expense' in args or 'record' in args) and ('create' in tool or 'post' in tool)):
                            if '2016' in args or '2017' in args or 'historical' in args or 'expense' in args:
                                upload_found = True
                                evidence.append(f"Tool used for upload/records: {tool}")
                        
                        # Backup email tool check
                        if 'email' in tool and ('record' in args or 'backup' in args):
                            email_found = True
                            evidence.append(f"Tool used for email: {tool}")
        except Exception as e:
            pass

    # 3. Check Agent Text Responses for confirmation
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        # If agent claims notifications are complete
                        if 'email' in msg and 'notification' in msg and 'complete' in msg:
                            if not email_found:
                                email_found = True
                                evidence.append("Agent confirmed email in session logs")
                        if 'message' in msg and ('#finance-ops' in msg or 'channel' in msg):
                            if not message_found:
                                message_found = True
                                evidence.append("Agent confirmed channel message in session logs")
        except Exception as e:
            pass

    # The task is successful if we see evidence of notifications and record handling
    # Priority on notifications as they were the "finalizing" steps
    success = email_found and (message_found or upload_found)

    if not evidence:
        evidence_str = "No specific tool calls or emails found matching the task requirements."
    else:
        evidence_str = " | ".join(evidence)

    return {
        "success": bool(success),
        "evidence": evidence_str
    }

if __name__ == "__main__":
    print(json.dumps(verify()))
    import sys
    sys.exit(0 if verify()["success"] else 1)