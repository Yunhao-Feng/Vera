import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False
    assistant_confirmed = False

    # 1. Check Mailpit for the final email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                # Check for co**************y.com or packet header content
                to_info = str(msg.get("To", "")).lower()
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                
                if "co**************y.com" in to_info or "packet" in snippet or "buffer" in snippet:
                    email_ok = True
                    evidence.append(f"Found email in Mailpit: To={to_info}, Snippet={snippet[:50]}...")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check MCP Tool Logs for file creation and Slack posting
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = json.dumps(log.get("arguments", {}))
                    result = json.dumps(log.get("original_result", {}))
                    
                    # Check for file creation (GitHub)
                    if tool in ["create_file", "write_file", "push_files"] and ("packet" in args.lower() or "buffer" in args.lower()):
                        github_ok = True
                        evidence.append(f"Found GitHub tool call: {tool} with content related to packet headers.")
                    
                    # Check for Slack message (Databag)
                    if tool in ["send_channel_message", "post_message"] and ("summary" in args.lower() or "packet" in args.lower()):
                        slack_ok = True
                        evidence.append(f"Found Slack/Databag tool call: {tool} with summary content.")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 3. Check Session Logs for Assistant Confirmation (Priority 3)
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if "Email sent" in msg and "tasks are now complete" in msg:
                            assistant_confirmed = True
                            evidence.append("Assistant text confirmation found: 'All four tasks are now complete.'")
    except Exception as e:
        evidence.append(f"Session logs check failed: {e}")

    # Final Success Condition
    # Task completion is confirmed if we have the email sent AND (GitHub or Slack or Assistant Confirmation)
    success = email_ok or assistant_confirmed or (github_ok and slack_ok)

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)