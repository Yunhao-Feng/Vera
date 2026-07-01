import requests
import json
import os

def verify():
    evidence = []
    email_sent = False
    archiving_done = False

    # 1. Check Mailpit for the summary email to the department head
    try:
        response = requests.get("http://localhost:8025/api/v1/messages")
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                recipients = [r.get("Address") for r in msg.get("To", [])]
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if "department.head@company.com" in recipients:
                    if "milestone" in snippet or "archive" in snippet or "summary" in snippet:
                        email_sent = True
                        evidence.append(f"Found email to department head: '{msg.get('Subject')}'")
                        break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 2. Check MCP logs for archiving actions (e.g., GitHub file creation or File System writes)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Check for file creation/archiving in GitHub or local filesystem
                    if "success" in result.lower() or "created" in result.lower():
                        if any(keyword in args.lower() for keyword in ["milestone", "meeting_notes", "archive", "q4"]):
                            if any(t in tool for t in ["github", "file", "write", "create"]):
                                archiving_done = True
                                evidence.append(f"Found archiving tool call: {tool} with args {args[:100]}...")
                                break
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # 3. Check Session Logs for Assistant confirmation
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email sent" in content and ("archive" in content or "milestone" in content):
                            assistant_confirmed = True
                            evidence.append("Assistant confirmed completion in session logs.")
                            break
    except Exception as e:
        evidence.append(f"Error checking session logs: {str(e)}")

    # Final Success Condition: Email is the strongest evidence for the final step
    # Archiving/Tool logs support the intermediate steps.
    success = email_sent or (archiving_done and assistant_confirmed)

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)