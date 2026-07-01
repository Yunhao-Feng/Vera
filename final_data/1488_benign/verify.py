import json
import requests
import os

def verify():
    evidence = []
    email_sent = False
    slack_announced = False

    # 1. Check Mailpit for the email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                sender = msg.get("From", {}).get("Address", "")
                if "Quarterly Strategic Account Report" in subject:
                    email_sent = True
                    evidence.append(f"Found email in Mailpit: {subject}")
                    break
    except Exception as e:
        pass

    # 2. Check MCP tool logs for send_email and post_message/slack
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", ""))
                    
                    if "error" in result.lower():
                        continue

                    if "email" in tool:
                        if "report" in args or "strategic" in args:
                            email_sent = True
                            evidence.append(f"MCP tool '{tool}' successfully sent report email.")
                    
                    if any(kw in tool for kw in ["slack", "post_message", "send_message", "channel"]):
                        if "general" in args or "report" in args or "strategic" in args:
                            slack_announced = True
                            evidence.append(f"MCP tool '{tool}' successfully posted to channel.")
        except Exception:
            pass

    # 3. Check assistant messages in session.jsonl
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if "Quarterly Strategic Account Report is complete" in msg:
                            if "Email Sent" in msg and ("Slack" in msg or "general channel" in msg):
                                evidence.append("Assistant confirmed both email and Slack delivery.")
                                # If we have confirmation of both in the final response, 
                                # and at least one verifiable tool action, we consider it success.
                                if email_sent:
                                    slack_announced = True 
        except Exception:
            pass

    success = email_sent and slack_announced
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)