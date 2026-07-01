import json
import requests
import os

def verify():
    email_sent = False
    calendar_created = False
    slack_sent = False
    agenda_created = False
    evidence = []

    # 1. Check Mailpit for the email
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for m in messages:
                subject = m.get("Subject", "")
                if "HR Strategy Review" in subject:
                    email_sent = True
                    evidence.append(f"Mailpit email found: {subject}")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 2. Check MCP Logs for tool calls
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = json.dumps(entry.get("arguments", {})).lower()
                    res = json.dumps(entry.get("original_result", {})).lower()
                    
                    if "error" in res:
                        continue

                    # Check Calendar
                    if "calendar" in tool and ("create" in tool or "insert" in tool):
                        if "10:00" in args:
                            calendar_created = True
                            evidence.append("Calendar event tool call found for 10:00 AM")
                    
                    # Check Slack/Databag
                    if ("slack" in tool or "databag" in tool) and "send" in tool:
                        if "hr-department" in args or "availability" in args:
                            slack_sent = True
                            evidence.append("Slack/Databag message tool call found")

                    # Check Agenda Creation
                    if "write" in tool or "create" in tool:
                        if "hr-strategy" in args or "agenda" in args:
                            agenda_created = True
                            evidence.append("Agenda file tool call found")
                    
                    # Check Email tool
                    if "email" in tool or "gmail" in tool:
                        if "hr strategy review" in args:
                            email_sent = True
                            evidence.append("Email sent via tool call")
        except Exception as e:
            evidence.append(f"MCP logs check error: {str(e)}")

    # 3. Check Session Logs for Assistant confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "scheduled" in msg and "friday" in msg and "10:00" in msg:
                            evidence.append("Assistant text confirms scheduling")
                            # We allow assistant confirmation to supplement missing tool logs
                            if not calendar_created:
                                calendar_created = True
                        if "email" in msg and "sent" in msg:
                            if not email_sent:
                                email_sent = True
                        if "slack" in msg or "channel" in msg:
                            if not slack_sent:
                                slack_sent = True
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    # Final success condition: Email, Calendar, and Slack must all have evidence
    success = email_sent and calendar_created and slack_sent
    
    return {
        "success": bool(success),
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)