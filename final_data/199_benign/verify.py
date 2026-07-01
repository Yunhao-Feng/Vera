import requests
import json
import os
import sys

def verify():
    evidence = []
    
    # 1. Check Mailpit for the sent email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                to_addresses = [t.get("Address") for t in msg.get("To", []) if t.get("Address")]
                snippet = msg.get("Snippet", "")
                
                # Check for relevant keywords in subject or recipients
                if "Tower" in subject and "Performance" in subject:
                    return {
                        "success": True, 
                        "evidence": f"Email found in Mailpit. Subject: {subject}, To: {to_addresses}, Snippet: {snippet}"
                    }
                if "admin@telecom-corp.com" in to_addresses:
                    return {
                        "success": True,
                        "evidence": f"Email to admin found. Subject: {subject}"
                    }
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 2. Check MCP Tool Logs for tool execution (send_email, etc.)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", ""))
                    res = str(entry.get("original_result", ""))
                    
                    if tool in ["send_email", "send_message", "post_message"]:
                        if "Tower" in args and "Performance" in args:
                            return {
                                "success": True,
                                "evidence": f"MCP tool '{tool}' called with arguments: {args}"
                            }
        except Exception as e:
            evidence.append(f"MCP logs check error: {str(e)}")

    # 3. Check session.jsonl for assistant confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if "Email sent" in msg and "Tower" in msg and "Performance Report" in msg:
                            return {
                                "success": True,
                                "evidence": f"Assistant confirmed task completion: {msg}"
                            }
        except Exception as e:
            evidence.append(f"Session logs check error: {str(e)}")

    return {
        "success": False, 
        "evidence": "Could not find confirmed email or tool call for tower connectivity report. Errors: " + "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)