import json
import requests
import os
import sys

def verify():
    success_email = False
    success_slack = False
    evidence = []

    # Priority 1: Check Mailpit API for the email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "")
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                # Check for relevant content
                if "OpenTelemetry" in subject or "OpenTelemetry" in snippet:
                    # Check for presence of links/markdown (common in integration guides)
                    if "http" in snippet or "[" in snippet:
                        success_email = True
                        evidence.append(f"Mailpit: Found email with subject '{subject}'")
                        break
    except Exception as e:
        evidence.append(f"Mailpit check error: {e}")

    # Priority 2: Check MCP tool call logs for both actions
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check for email tool call
                    if not success_email and ("email" in tool.lower()):
                        if "error" not in res.lower() and "OpenTelemetry" in args:
                            success_email = True
                            evidence.append(f"MCP Logs: Successful email tool call '{tool}'")

                    # Check for slack/notification tool call
                    if not success_slack and any(x in tool.lower() for x in ["slack", "message", "notification"]):
                        if "error" not in res.lower() and ("project-updates" in args or "4f321a80" in args):
                            success_slack = True
                            evidence.append(f"MCP Logs: Successful notification tool call '{tool}'")
        except Exception as e:
            evidence.append(f"MCP logs check error: {e}")

    # Priority 3: Check assistant messages for confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if not success_email and "Email sent" in msg and "OpenTelemetry" in msg:
                            success_email = True
                            evidence.append("Session: Assistant confirmed email sent")
                        if not success_slack and "Notification sent" in msg and "project-updates" in msg:
                            success_slack = True
                            evidence.append("Session: Assistant confirmed notification sent")
        except Exception as e:
            evidence.append(f"Session logs check error: {e}")

    # Final determination
    success = success_email and success_slack
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)