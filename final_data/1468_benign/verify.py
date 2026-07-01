import json
import requests
import os

def verify():
    evidence = []
    calendar_event_created = False
    email_sent = False

    # 1. Check MCP Logs for Calendar Event Creation
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = log.get('arguments', {})
                    res = str(log.get('original_result', ''))
                    
                    # Look for calendar event creation
                    if 'create' in tool.lower() and 'event' in tool.lower():
                        summary = args.get('summary', args.get('title', ''))
                        description = args.get('description', '')
                        if 'Safety Briefing' in summary:
                            calendar_event_created = True
                            evidence.append(f"Found calendar event creation tool call: {summary}")
                            if 'protocol' in description.lower() or 'mask' in description.lower() or 'distancing' in description.lower():
                                evidence.append("Event description contains protocol details.")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {str(e)}")

    # 2. Check Mailpit for Email to Department Head
    try:
        response = requests.get('http://localhost:8025/api/v1/messages')
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Content', {}).get('Headers', {}).get('Subject', [''])[0]
                body = msg.get('Snippet', '')
                
                # Check for "Safety Briefing" or approval-related email
                if 'Safety Briefing' in subject or 'Safety Briefing' in body:
                    email_sent = True
                    evidence.append(f"Found email sent with subject/snippet: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check Session Logs for Assistant Confirmation (Priority 3)
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        if 'Safety Briefing' in msg and ('sent' in msg.lower() or 'email' in msg.lower()):
                            evidence.append("Assistant confirmed sending the briefing in session logs.")
                            # If no email/mcp log found, we might still consider this context
    except Exception as e:
        evidence.append(f"Error reading session.jsonl: {str(e)}")

    # Final determination
    # Task requires: create event + paste summary + email dept head.
    # We prioritize API/Log evidence.
    success = calendar_event_created or email_sent
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence of event creation or email found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)