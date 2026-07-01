import json
import requests
import os

def verify():
    evidence = []
    email_sent = False
    tracker_updated = False
    milestones_extracted = False

    # 1. Check Mailpit for the email to the project manager
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_addr = msg.get("To", [{}])[0].get("Address", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for sarah miller or project orion in email
                if "sarah.miller" in to_addr or "orion" in subject:
                    email_sent = True
                    evidence.append(f"Email found in Mailpit: To={to_addr}, Subject={subject}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 2. Check MCP Tool Logs for channel updates and milestones
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Look for message being sent to Project Tracker
                    if "Project Tracker" in args and ("milestone" in args.lower() or "deadline" in args.lower()):
                        tracker_updated = True
                        evidence.append(f"Found MCP log updating Project Tracker channel: {args[:200]}")
                    
                    # Look for evidence of transcript extraction (Departmental Planning)
                    if "Departmental Planning" in args and "milestone" in result.lower():
                        milestones_extracted = True
                        evidence.append("Found MCP log extracting milestones from Departmental Planning transcript")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # 3. Check Session logs for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "project tracker" in msg and "email" in msg:
                            evidence.append("Assistant confirmed completion in session logs.")
    except Exception as e:
        evidence.append(f"Error checking session logs: {e}")

    # Final success criteria: Email sent AND (Tracker updated OR confirmation of extraction/update)
    success = email_sent and (tracker_updated or milestones_extracted)
    
    # Fallback: if email wasn't found in mailpit (maybe tool failed but assistant claimed it?), 
    # check if logs show tool call attempt.
    if not success and email_sent:
        # Check if we at least saw the tracker update
        success = tracker_updated
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)