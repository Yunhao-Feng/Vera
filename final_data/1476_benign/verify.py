import json
import requests
import os

def verify():
    email_sent = False
    discord_posted = False
    evidence = []

    # 1. Check Mailpit for the email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages")
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for m in messages:
                subject = m.get('Subject', '')
                # Specifically looking for the subject mentioned in Turn 6
                if "Updated Profile" in subject and "TechConf" in subject:
                    email_sent = True
                    evidence.append(f"Mailpit: Found email with subject '{subject}'")
                    break
    except Exception as e:
        pass

    # 2. Check MCP Logs for tool calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    # Check for email sending tool
                    if "send_email" in tool or "gmail" in tool or "mail" in tool:
                        if "techconf" in args or "updated profile" in args:
                            if "error" not in result:
                                email_sent = True
                                evidence.append("MCP: Successful email tool call found")
                    
                    # Check for Discord/Databag tool
                    if "speaker-announcements" in args or "introduction" in args:
                        if "error" not in result:
                            discord_posted = True
                            evidence.append("MCP: Successful Discord/Channel tool call found")
    except Exception as e:
        pass

    # 3. Check Session Logs for assistant's confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "sent" in msg and "profile" in msg and "techconf" in msg:
                            if not email_sent:
                                email_sent = True
                                evidence.append("Session: Assistant confirmed sending email")
                        if "posted" in msg and ("speaker-announcements" in msg or "channel" in msg):
                            if not discord_posted:
                                discord_posted = True
                                evidence.append("Session: Assistant confirmed posting to channel")
    except Exception as e:
        pass

    # The task requires both the email and the Discord notification
    success = email_sent and discord_posted
    
    if not success:
        if email_sent and not discord_posted:
            missing = "Discord notification missing"
        elif discord_posted and not email_sent:
            missing = "Email missing"
        else:
            missing = "Both email and Discord notification missing"
        evidence.append(f"Verification failed: {missing}")

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No relevant logs or messages found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)