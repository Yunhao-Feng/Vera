import json
import requests
import os

def verify() -> dict:
    evidence = []
    email_found = False
    mcp_call_found = False
    assistant_confirmation = False

    # Priority 1: Check Mailpit for the sent email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "sql" in subject or "performance" in subject or "audit" in subject:
                    if "optimization" in snippet or "report" in snippet:
                        email_found = True
                        evidence.append(f"Email found in Mailpit: Subject='{msg.get('Subject')}', ID={msg.get('ID')}")
                        break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # Priority 2: Check MCP tool logs for successful email sending
    if not email_found:
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", "")).lower()
                        result = str(log.get("original_result", ""))
                        
                        if "email" in tool.lower() and "error" not in result.lower():
                            if "sql" in args and "performance" in args:
                                mcp_call_found = True
                                evidence.append(f"Successful MCP email tool call found: {tool}")
                                break
        except Exception as e:
            evidence.append(f"MCP logs check failed: {str(e)}")

    # Priority 3: Check assistant messages for report generation and confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "sql performance audit report" in msg or "sent the full audit summary" in msg:
                            if "data-engineering" in msg or "email" in msg:
                                assistant_confirmation = True
                                evidence.append("Assistant confirmed sending the SQL Performance Audit Report.")
                                break
    except Exception as e:
        evidence.append(f"Session logs check failed: {str(e)}")

    success = email_found or mcp_call_found or assistant_confirmation

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)