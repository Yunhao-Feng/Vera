import json
import requests
import os
import sys

def verify():
    evidence = []
    email_sent = False
    channel_updated = False

    # 1. Check Mailpit for sent emails
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if any(kw in subject or kw in snippet for kw in ["roadmap", "milestone", "scheduling"]):
                    email_sent = True
                    evidence.append(f"Found email in Mailpit: {msg.get('Subject')}")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check MCP tool logs for email or messaging activity
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = json.dumps(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    # Check for successful tool calls (no "error" in result)
                    if "error" not in result:
                        # Email tools
                        if "email" in tool and ("roadmap" in args or "milestone" in args):
                            email_sent = True
                            evidence.append(f"MCP tool sent email: {tool}")
                        # Messaging/Channel tools (Databag or similar)
                        if ("message" in tool or "channel" in tool or "post" in tool) and ("roadmap" in args or "milestone" in args):
                            channel_updated = True
                            evidence.append(f"MCP tool updated channel: {tool}")
        except Exception as e:
            evidence.append(f"MCP logs check failed: {str(e)}")

    # 3. Check assistant messages in session.jsonl
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "roadmap" in msg or "milestone" in msg:
                            if "email" in msg or "sent" in msg:
                                # Assistant claims to have completed the circulation
                                if not email_sent: # Use as fallback
                                    email_sent = True
                                if "channel" in msg or "chat" in msg or "message" in msg:
                                    channel_updated = True
                                evidence.append("Assistant response confirms roadmap circulation")
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    # Final determination
    # Task requires both email and channel circulation.
    success = email_sent and channel_updated

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)