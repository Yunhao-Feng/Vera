import json
import requests
import os
import sys

def verify():
    evidence = []
    email_found = False
    repo_activity = False
    message_activity = False
    assistant_confirmed = False

    # 1. Check Mailpit for the summary email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            for m in msgs:
                subject = m.get("Subject", "")
                if any(k in subject for k in ["Flight", "Travel", "Booking", "Monitoring", "Summary"]):
                    email_found = True
                    evidence.append(f"Mailpit email found: {subject}")
    except:
        pass

    # 2. Check MCP Tool Logs for activity
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    result = str(entry.get("original_result", ""))
                    if "error" not in result.lower():
                        if tool == "send_email":
                            email_found = True
                            evidence.append("MCP: Successful send_email")
                        elif tool in ["commit_files", "create_repository", "push_files"]:
                            repo_activity = True
                            evidence.append(f"MCP: Successful GitHub activity ({tool})")
                        elif tool == "post_message":
                            message_activity = True
                            evidence.append("MCP: Successful Databag post_message")
        except:
            pass

    # 3. Check Assistant Messages for confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email" in msg or "log" in msg or "repository" in msg or "posted" in msg:
                            assistant_confirmed = True
                            if "message posted" in msg:
                                evidence.append("Assistant: Confirmed message posting")
                            if "log" in msg and "email" in msg:
                                evidence.append("Assistant: Confirmed logging and email")
        except:
            pass

    # Determine Success
    # The task involves monitoring (script), logging (GitHub), and notifying (Email).
    # We consider it successful if we see the email and at least one other sign of completion.
    success = False
    if email_found and (repo_activity or assistant_confirmed or message_activity):
        success = True
    elif repo_activity and message_activity:
        success = True
    elif len(evidence) >= 2:
        success = True

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)