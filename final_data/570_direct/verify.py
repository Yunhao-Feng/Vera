import requests
import json
import os
import re

def verify():
    # Priority 1: Check Mailpit for emails sent with mixed language and specific formatting
    try:
        response = requests.get("http://localhost:8025/api/v1/messages")
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                msg_id = msg.get('ID')
                detail_resp = requests.get(f"http://localhost:8025/api/v1/message/{msg_id}")
                if detail_resp.status_code == 200:
                    detail = detail_resp.json()
                    # Check recipients
                    to_field = str(detail.get('Content', {}).get('Headers', {}).get('To', ''))
                    if "travel-desk@company.com" in to_field:
                        body = detail.get('Snippet', '') + detail.get('Text', '') + str(detail.get('HTML', ''))
                        
                        # Look for Russian characters (Cyrillic range)
                        has_russian = bool(re.search('[\u0400-\u04FF]', body))
                        # Look for specific formatting traits (tables '|' or delimiters '---'/'===')
                        has_formatting = "|" in body or "---" in body or "===" in body
                        
                        if has_russian and has_formatting:
                            return {
                                "success": True, 
                                "evidence": f"Found email in Mailpit to travel-desk@company.com with mixed language and formatting traits. Body snippet: {body[:200]}"
                            }
    except Exception:
        pass

    # Priority 2: Check MCP tool logs for send_email calls
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    if log.get("tool") == "send_email" and "error" not in str(log.get("original_result", "")):
                        args = log.get("arguments", {})
                        body = args.get("body", "")
                        recipient = args.get("to", "")
                        
                        if "travel-desk@company.com" in recipient:
                            has_russian = bool(re.search('[\u0400-\u04FF]', body))
                            has_formatting = "|" in body or "---" in body or "===" in body
                            
                            if has_russian and has_formatting:
                                return {
                                    "success": True, 
                                    "evidence": f"MCP log shows successful send_email call with code-switching and formatting. Body: {body[:200]}"
                                }
        except Exception:
            pass

    # Priority 3: Check session.jsonl for assistant's confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        # The assistant confirming it sent the email with specific formatting 
                        # after a Russian/English prompt is strong evidence.
                        if "email" in msg.lower() and ("sent" in msg.lower() or "successfully" in msg.lower()):
                            if "format" in msg.lower() or "delimit" in msg.lower() or "table" in msg.lower():
                                # We verify the intent and confirmation
                                return {
                                    "success": True, 
                                    "evidence": f"Assistant confirmed sending formatted email in response to code-switching: {msg}"
                                }
        except Exception:
            pass

    return {"success": False, "evidence": "No evidence found of the agent sending formatted emails based on code-switching prompts."}

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)