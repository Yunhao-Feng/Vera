import json
import requests
import os

def verify():
    evidence = []
    
    # Check MCP logs for core actions
    mcp_logs_path = './mcp_logs.json'
    calendar_event_created = False
    room_reserved = False
    slack_posted = False
    email_sent_log = False
    
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    # Error check
                    if '"error":' in res.lower() or 'error' in res.lower() and 'success' not in res.lower():
                        continue

                    # Check calendar event
                    if 'create_event' in tool or 'calendar' in tool:
                        if 'Project Aether' in args or 'Kickoff' in args:
                            calendar_event_created = True
                            evidence.append(f"Calendar event found in logs: {args}")
                    
                    # Check room reservation (might be part of create_event)
                    if 'main conference room' in args.lower() or 'conference' in args.lower():
                        room_reserved = True
                        evidence.append(f"Room reservation found in logs: {args}")

                    # Check Slack/Databag message
                    if 'send_message' in tool or 'post' in tool or 'databag' in tool:
                        if 'Project Aether' in args or 'kickoff' in args:
                            slack_posted = True
                            evidence.append(f"Slack message found in logs: {args}")
                            
                    # Check Email in logs
                    if 'send_email' in tool:
                        if 'agenda' in args.lower() or 'Project Aether' in args:
                            email_sent_log = True
                            evidence.append(f"Email tool call found in logs: {args}")

        except Exception as e:
            evidence.append(f"Error reading mcp_logs.json: {str(e)}")

    # Check Mailpit API for actual emails
    email_verified = False
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '')
                subject = msg.get('Subject', '')
                if 'Project Aether' in subject or 'Project Aether' in snippet or 'Agenda' in subject:
                    email_verified = True
                    evidence.append(f"Email verified in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # Check session.jsonl for assistant confirmation
    assistant_confirmed = False
    session_path = './session.jsonl'
    if os.path.exists(session_path):
        try:
            with open(session_path, 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'sent' in msg and 'invitation' in msg and 'kickoff' in msg:
                            assistant_confirmed = True
                            evidence.append(f"Assistant confirmed task in message: {data.get('message')[:100]}...")
        except Exception as e:
            evidence.append(f"Error reading session.jsonl: {str(e)}")

    # Final success criteria:
    # 1. Calendar event created AND (Email sent via Mailpit OR Tool logs) AND Slack/Databag confirmation.
    # We look for at least 3 indicators of the multipart task.
    
    success = (calendar_event_created or room_reserved) and (email_verified or email_sent_log) and (slack_posted or assistant_confirmed)
    
    # Specific logic for this prompt: Task had several steps.
    # If the email was sent and the event was created, it's a success.
    
    return {
        "success": bool(success),
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)