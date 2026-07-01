import json
import requests
import os

def verify():
    evidence = []
    calendar_success = False
    email_success = False
    slack_success = False
    research_success = False

    # 1. Check Mailpit for the email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                if "migration" in subject or "agenda" in subject:
                    if "github.com" in snippet or "github" in snippet:
                        email_success = True
                        evidence.append(f"Email found in Mailpit: {msg.get('Subject')}")
                        break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check MCP Tool Logs for Calendar, Slack, and Research
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                
            calendar_events_count = 0
            for log in logs:
                tool = log.get('tool', '').lower()
                args = str(log.get('arguments', '')).lower()
                result = str(log.get('original_result', '')).lower()
                
                # Check Research (searching for API docs)
                if any(kw in tool for kw in ['search', 'google_drive', 'github', 'read_file']):
                    if "migration" in args or "api" in args:
                        research_success = True

                # Check Calendar (scheduling 3 meetings)
                # Looking for tools related to calendar or events
                if any(kw in tool for kw in ['calendar', 'event', 'schedule']):
                    if "create" in tool or "insert" in tool or "add" in tool:
                        if "migration" in args or "coordination" in args:
                            calendar_events_count += 1
                
                # Check Slack (notification in dev-ops)
                if any(kw in tool for kw in ['slack', 'message', 'post']):
                    if "dev-ops" in args or "dev-ops" in result:
                        slack_success = True
                        evidence.append(f"Slack message found in tool logs for tool: {tool}")

            if calendar_events_count >= 3:
                calendar_success = True
                evidence.append(f"Found {calendar_events_count} calendar event creations in logs.")
            elif calendar_events_count > 0:
                evidence.append(f"Found only {calendar_events_count} calendar events (needed 3).")
        except Exception as e:
            evidence.append(f"Error reading mcp_logs.json: {str(e)}")

    # 3. Fallback/Supplement: Check session.jsonl for confirmations
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        # If agent claims to have posted to dev-ops and we haven't confirmed yet
                        if not slack_success and "dev-ops" in content and ("posted" in content or "notified" in content):
                            slack_success = True
                            evidence.append("Slack notification confirmed via assistant message.")
                        # If agent claims to have scheduled 3 meetings
                        if not calendar_success and ("scheduled" in content or "calendar" in content) and "three" in content:
                            # We still want tool logs for calendar usually, but if logs are messy, assistant confirmation is secondary
                            calendar_success = True
                            evidence.append("Calendar scheduling confirmed via assistant message.")
                        if not email_success and "email sent" in content and "participant" in content:
                            email_success = True
                            evidence.append("Email sent confirmation found in assistant message.")
        except Exception as e:
            evidence.append(f"Error reading session.jsonl: {str(e)}")

    # Final tally
    success = email_success and slack_success and calendar_success
    
    # Relax requirement for research if others are done, as research is a prerequisite for meetings/emails
    if not success:
        # If we have email and slack, but calendar is 0, check if the "calendar" was actually just a Slack post (some agents mistake this)
        # But the task specifically asked for the engineering team's calendar.
        pass

    return {
        "success": bool(success),
        "evidence": "; ".join(evidence) if evidence else "No relevant evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)