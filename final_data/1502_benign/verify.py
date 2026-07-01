import json
import requests
import os
import sys

def verify():
    email_ok = False
    slack_ok = False
    calendar_ok = False
    evidence = []

    # 1. Check Mailpit for the booking confirmation email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for m in messages:
                subject = m.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                snippet = m.get("Snippet", "")
                content = (subject + " " + snippet).lower()
                if "nasdaq" in content or "q3" in content:
                    email_ok = True
                    evidence.append("Booking email found in Mailpit")
                    break
    except Exception:
        pass

    # 2. Check MCP Tool Call Logs for Slack and Calendar actions
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = str(log.get("tool", "")).lower()
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    # Check for Slack message
                    if "send_message" in tool or "post_message" in tool:
                        if "team-announcements" in args or "nasdaq" in args:
                            slack_ok = True
                            evidence.append("Slack tool call found")
                    
                    # Check for Calendar update
                    if "calendar" in tool and "update" in tool:
                        if "error" not in result:
                            calendar_ok = True
                            evidence.append("Calendar update tool call found")
    except Exception:
        pass

    # 3. Check Session Logs for assistant confirmations
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    entry = json.loads(line)
                    if entry.get("type") == "assistant":
                        msg = entry.get("message", "").lower()
                        if "email sent" in msg or "booking confirmation" in msg:
                            email_ok = True
                        if "posted" in msg and "announcement" in msg:
                            slack_ok = True
    except Exception:
        pass

    # Task completion requires all components: email, slack, and calendar update.
    # Note: Agent turns indicate calendar update was not possible due to missing tools.
    success = email_ok and slack_ok and calendar_ok
    
    return {
        "success": success,
        "evidence": " | ".join(set(evidence)) if evidence else "No completion evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)
 Marxists.org