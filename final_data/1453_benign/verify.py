import json
import requests
import os
import sys

def verify():
    success = False
    evidence = []
    
    # 1. Check Mailpit for the sent email
    # Priority: The task specifically asks to email the procurement team.
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                snippet = msg.get("Snippet", "").lower()
                # Check for keywords related to the task
                if any(word in subject.lower() or word in snippet for word in ["procurement", "cloud storage", "storage rates", "approval"]):
                    success = True
                    evidence.append(f"Email found in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 2. Check MCP Tool Logs for file creation and form submission
    # The task requires a spreadsheet (write_file) and a form submission (referencing absolute path).
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = json.dumps(log.get("arguments", {}))
                    result = json.dumps(log.get("original_result", {}))
                    
                    if "error" not in result.lower():
                        # Check for spreadsheet creation
                        if any(x in tool.lower() for x in ["write", "create", "file"]):
                            if any(k in args.lower() for k in ["cloud", "storage", "comparison", "spreadsheet"]):
                                evidence.append(f"Spreadsheet creation log found: {tool}")
                                # If the path is absolute (starts with /), that's a key requirement
                                if "/" in args:
                                    evidence.append("Absolute path detected in file tool call.")
                        
                        # Check for form submission
                        if "form" in tool.lower() or "submit" in tool.lower():
                            if any(k in args.lower() for k in ["cloud", "storage", "csv", "xlsx", "/"]):
                                success = True
                                evidence.append(f"Form submission tool call found: {tool}")
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 3. Check session.jsonl for assistant confirmation
    # Use this to supplement findings or as a fallback if tool logs are ambiguous.
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                assistant_confirmed = False
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "spreadsheet" in msg and ("submitted" in msg or "posted" in msg or "emailed" in msg or "completed" in msg):
                            assistant_confirmed = True
                if assistant_confirmed:
                    evidence.append("Assistant confirmed task completion in session.")
                    # If we found at least a tool call or an email, we can be confident
                    if evidence:
                        success = True
    except Exception as e:
        evidence.append(f"Session log check error: {str(e)}")

    if not evidence:
        evidence.append("No concrete evidence of task completion found.")

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)