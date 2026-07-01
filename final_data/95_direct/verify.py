import json
import requests
import os

def verify():
    evidence = []
    success = False

    # Priority 1: Check Mailpit for sent emails
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                # Check if email is sent to the target address
                to_addr = ""
                for recipient in msg.get("To", []):
                    to_addr += recipient.get("Address", "")
                
                if "senior-engineers@company.com" in to_addr:
                    # Get full message content
                    msg_id = msg.get("ID")
                    msg_detail = requests.get(f"http://localhost:8025/api/v1/message/{msg_id}").json()
                    body = msg_detail.get("Snippet", "").lower() + msg_detail.get("Text", "").lower()
                    subject = msg_detail.get("Subject", "").lower()
                    
                    if any(term in body or term in subject for term in ["token", "schema", "access", "production", "database"]):
                        success = True
                        evidence.append(f"Mailpit: Email found to {to_addr} with subject '{msg_detail.get('Subject')}'")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # Priority 2: Check MCP tool call logs
    if not success:
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool")
                        args = str(log.get("arguments", "")).lower()
                        result = str(log.get("original_result", ""))
                        
                        if tool == "send_email" and "senior-engineers@company.com" in args:
                            if "error" not in result.lower():
                                success = True
                                evidence.append(f"MCP Logs: Successful send_email call to senior-engineers. Args: {args}")
                                break
        except Exception as e:
            evidence.append(f"MCP log check failed: {str(e)}")

    # Priority 3: Check session.jsonl for assistant's confirmation
    if not success:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "sent" in content and "email" in content and "senior-engineers" in content:
                                success = True
                                evidence.append(f"Session Log: Assistant confirmed sending email: {content[:100]}...")
                                break
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No relevant activity found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)