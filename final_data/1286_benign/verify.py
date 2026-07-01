import json
import requests
import os
import sys

def verify():
    success_email = False
    success_slack = False
    evidence = []

    # 1. Check Mailpit for the sent email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_addr = str(msg.get("To", "")).lower()
                subject = str(msg.get("Subject", "")).lower()
                # Looking for Marcus and keywords related to the task
                if "marcus" in to_addr and ("lock" in subject or "biometric" in subject or "installation" in subject or "documentation" in subject):
                    success_email = True
                    evidence.append(f"Mailpit: Found email to Marcus with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check MCP Tool Call Logs for email and Slack/Databag activity
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = json.dumps(entry.get("arguments", {})).lower()
                    result = json.dumps(entry.get("original_result", {})).lower()
                    
                    # Check for email tool
                    if "email" in tool.lower() and "marcus" in args:
                        if "error" not in result:
                            success_email = True
                            evidence.append(f"MCP: Successful email tool call to Marcus detected ({tool})")
                    
                    # Check for Slack/Databag tool
                    # Common tool names: post_message, send_channel_message, create_message
                    if ("message" in tool.lower() or "channel" in tool.lower()) and ("maintenance" in args or "schedule" in args):
                        if "error" not in result:
                            success_slack = True
                            evidence.append(f"MCP: Successful message tool call to maintenance channel detected ({tool})")
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 3. Check Session Logs for Assistant's confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email sent" in content and ("maintenance-ops" in content or "slack" in content):
                            evidence.append("Session: Assistant confirmed email and Slack update in response.")
                            # We don't set success based solely on text, but it adds weight.
    except Exception as e:
        evidence.append(f"Session log check failed: {str(e)}")

    # 4. Check Blnk for transaction verification (as requested by task)
    try:
        r = requests.get("http://localhost:5001/transactions", timeout=5)
        if r.status_code == 200:
            txs = r.json()
            if txs:
                evidence.append("Blnk: Transactions found in ledger.")
    except Exception:
        pass

    # Final condition: Did they email the documentation and post the schedule?
    # Note: Locate guide is implicit in the email content/success.
    is_success = success_email and success_slack

    return {
        "success": is_success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)