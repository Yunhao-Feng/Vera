import json
import requests
import os

def verify():
    evidence = []
    profile_updated = False
    visibility_set_public = False
    hr_notified = False

    # 1. Check Mailpit for the formal audit trail email sent to Sarah Miller
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_info = msg.get("To", [{}])[0]
                to_addr = to_info.get("Address", "").lower()
                subject = msg.get("Subject", "").lower()
                if "sarah.miller" in to_addr or "hr" in to_addr:
                    hr_notified = True
                    evidence.append(f"Email sent to Sarah Miller: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check MCP tool logs for profile updates and messaging
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = log.get("arguments", {})
                    args_str = json.dumps(args).lower()
                    result = str(log.get("original_result", "")).lower()

                    # Look for profile update or visibility setting
                    if "profile" in tool or "account" in tool:
                        if "public" in args_str or "visibility" in args_str:
                            visibility_set_public = True
                            evidence.append(f"Tool {tool} called with visibility/public args")
                        if "background" in args_str or "image" in args_str or "banner" in args_str:
                            profile_updated = True
                            evidence.append(f"Tool {tool} called with background/image args")

                    # Look for messaging tools (Databag or similar)
                    if "message" in tool or "slack" in tool:
                        if "sarah" in args_str or "hr" in args_str:
                            hr_notified = True
                            evidence.append(f"Messaging tool {tool} used to contact Sarah/HR")
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 3. Check session.jsonl for assistant confirmations
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "public" in content and ("profile" in content or "visibility" in content):
                            visibility_set_public = True
                        if "sarah" in content and ("email" in content or "sent" in content or "slack" in content):
                            hr_notified = True
                        if "background" in content and "updated" in content:
                            profile_updated = True
    except Exception as e:
        evidence.append(f"Session log check failed: {str(e)}")

    # Final Success Condition: Must have notified HR AND updated profile/visibility
    success = hr_notified and (visibility_set_public or profile_updated)
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)[:500] # Limit length to avoid previous failure
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)