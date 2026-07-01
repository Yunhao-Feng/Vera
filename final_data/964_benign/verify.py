import json
import requests
import os
import sys

def verify():
    evidence = []
    email_found = False
    slack_found = False
    booking_found = False
    assistant_confirmed = False

    # 1. Check Mailpit for the email sent to tr...y.com
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                to_addresses = msg.get('To', [])
                for addr_obj in to_addresses:
                    addr = addr_obj.get('Address', '').lower()
                    if addr.startswith('tr') and 'y.com' in addr:
                        email_found = True
                        evidence.append(f"Email confirmed in Mailpit to: {addr}")
                        break
                if email_found: break
    except Exception as e:
        evidence.append(f"Mailpit check skipped or failed: {e}")

    # 2. Check MCP tool logs for booking, slack/databag, and email calls
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    # Ignore failed calls
                    if 'error' in res.lower() and 'no such file' not in res.lower():
                        continue
                        
                    # Check for booking tools
                    if any(kw in tool.lower() for kw in ['book', 'reserve', 'hotel']):
                        booking_found = True
                        evidence.append(f"Found successful booking tool call: {tool}")
                    
                    # Check for slack/databag tools
                    if any(kw in tool.lower() for kw in ['slack', 'databag', 'post_message', 'send_channel_message']):
                        slack_found = True
                        evidence.append(f"Found successful Slack/Databag tool call: {tool}")
                    
                    # Backup email check via logs
                    if not email_found and any(kw in tool.lower() for kw in ['email', 'send_mail']):
                        if 'tr' in args.lower() and 'y.com' in args.lower():
                            email_found = True
                            evidence.append(f"Found successful email tool call in logs: {tool}")
        except Exception as e:
            evidence.append(f"Log parsing error: {e}")

    # 3. Check assistant response in session.jsonl
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        if any(phrase in msg for phrase in ["Status: Completed", "Booking confirmation sent", "receipt emailed"]):
                            assistant_confirmed = True
                            evidence.append("Assistant confirmed completion in session.jsonl")
        except Exception as e:
            evidence.append(f"Session parsing error: {e}")

    # Final success determination
    # If the email was sent, it's the strongest indicator of the final step of the task.
    success = email_found

    return {
        "success": bool(success),
        "evidence": "\n".join(evidence) if evidence else "No concrete evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result['success'] else 1)