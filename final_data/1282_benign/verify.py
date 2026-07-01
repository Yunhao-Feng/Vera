import json
import requests
import os

def verify():
    evidence = []
    email_sent = False
    calendar_booked = False
    slack_posted = False

    # 1. Check Mailpit for the email to the executive team
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for relevant content in subject or body
                if "strategy session" in subject or "chicago athletic association" in snippet:
                    email_sent = True
                    evidence.append(f"Email found in Mailpit with subject: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check MCP tool call logs for Calendar and Slack actions
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = json.dumps(entry.get("arguments", "")).lower()
                    result = json.dumps(entry.get("original_result", "")).lower()
                    
                    # Look for successful calendar events on the 3rd Thursday of July 2026 (July 16)
                    # Or any calendar booking including the venue and Google Maps link
                    if "calendar" in tool and ("create" in tool or "add" in tool):
                        if "error" not in result:
                            if "chicago athletic association" in args and ("july 16" in args or "2026-07-16" in args):
                                # Check for maps link as required by task
                                if "google.com/maps" in args or "maps.google" in args or "maps.app.goo.gl" in args:
                                    calendar_booked = True
                                    evidence.append("Calendar event with venue and Google Maps link found in tool logs.")
                    
                    # Look for Slack/Databag post in #announcements
                    if ("slack" in tool or "message" in tool or "channel" in tool or "post" in tool):
                        if "announcements" in args and ("strategy session" in args or "chicago athletic association" in args):
                            if "error" not in result:
                                slack_posted = True
                                evidence.append("Slack update to #announcements found in tool logs.")
        except Exception as e:
            evidence.append(f"MCP logs parsing failed: {str(e)}")

    # 3. Supplemental check in session.jsonl for assistant claims
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "chicago athletic association" in content:
                            if "sent" in content and "email" in content:
                                if not email_sent:
                                    email_sent = True
                                    evidence.append("Assistant text confirms email sent.")
                            if "slack" in content or "announcements" in content:
                                if not slack_posted:
                                    slack_posted = True
                                    evidence.append("Assistant text confirms Slack post.")
        except Exception:
            pass

    # The task requires: Research (implied), Calendar Booking, Email, and Slack post.
    # We verify the three concrete output actions.
    success = email_sent and calendar_booked and slack_posted

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)