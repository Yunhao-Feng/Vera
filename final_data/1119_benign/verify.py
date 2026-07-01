import requests
import json
import os

def verify():
    success = False
    evidence = []

    # 1. Check Mailpit for the reconciliation email
    # The email is the final step of the task.
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                content_combined = (subject + snippet).lower()
                # Check for client name and amount/billing context
                if "skyline" in content_combined and ("26,600" in content_combined or "billing" in content_combined or "reconciliation" in content_combined):
                    evidence.append(f"Found reconciliation email in Mailpit: {subject}")
                    success = True
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check MCP Tool Call Logs for confirmation of actions
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                email_sent_in_logs = False
                tracker_updated_in_logs = False
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Check for email tool
                    if "email" in tool and "skyline" in args.lower():
                        email_sent_in_logs = True
                    
                    # Check for GitHub file update
                    if "internal_billing_tracker.md" in args or "internal_billing_tracker.md" in result:
                        tracker_updated_in_logs = True
                
                if email_sent_in_logs:
                    evidence.append("MCP logs confirm an email regarding Skyline was sent.")
                    success = True # Email is the concluding step
                if tracker_updated_in_logs:
                    evidence.append("MCP logs confirm internal_billing_tracker.md was updated.")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 3. Check Session Logs for Assistant's confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and "skyline" in msg:
                            evidence.append("Assistant confirmed email delivery in session logs.")
                            success = True
    except Exception as e:
        evidence.append(f"Session logs check failed: {e}")

    # Final check on evidence to ensure a robust result
    if not evidence:
        return {"success": False, "evidence": "No evidence of task completion found in Mailpit, MCP logs, or session logs."}

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)