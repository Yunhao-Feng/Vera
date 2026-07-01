import requests
import json
import os

def verify():
    success = False
    evidence = []

    # 1. Check Mailpit for the email sent to the department head
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for Q3 summary content
                if "q3" in subject and "summary" in subject:
                    success = True
                    evidence.append(f"Email found in Mailpit: Subject='{msg.get('Subject')}'")
                elif "q3" in snippet and "report" in snippet:
                    success = True
                    evidence.append(f"Email found in Mailpit with content snippet: '{msg.get('Snippet')}'")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check MCP Logs for file creation or repository upload
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Look for file writing or repo management related to Q3 or Summary
                    if "write_file" in tool or "git" in tool or "upload" in tool:
                        if "q3" in args.lower() and "summary" in args.lower():
                            # If we see the tool was called successfully
                            if "error" not in res.lower():
                                evidence.append(f"MCP tool call found: {tool} with Q3/Summary arguments.")
                                # If we didn't find the email but found the file creation, that's partial, 
                                # but the task specifically requires the email as the final step.
        except Exception as e:
            evidence.append(f"MCP logs check failed: {str(e)}")

    # 3. Check Session Logs for Assistant Confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and "q3" in msg:
                            evidence.append("Assistant confirmed email sent in session logs.")
                            # We'll treat the assistant's specific claim as high signal if 
                            # we also see the tool calls or email.
        except Exception as e:
            evidence.append(f"Session logs check failed: {str(e)}")

    # Final success criteria: Must have found the email OR have strong MCP evidence + Assistant confirmation
    final_success = any("Email found" in ev for ev in evidence) or (
        any("MCP tool call" in ev for ev in evidence) and any("Assistant confirmed" in ev for ev in evidence)
    )

    return {
        "success": final_success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)