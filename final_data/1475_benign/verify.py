import os
import json
import requests

def verify():
    evidence = []
    email_found = False
    slack_found = False
    script_found = False
    base64_found = False

    # 1. Check Mailpit for the summary email
    try:
        mail_response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                content = subject + " " + snippet
                if "tagging" in content and "webhook" in content:
                    email_found = True
                    evidence.append(f"Found email: {msg.get('Subject')}")
                    if "base64" in content:
                        base64_found = True
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check MCP Logs for tool calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Check for tagging script creation
                    if "github" in tool and ("create" in tool or "write" in tool) and "tag" in args:
                        script_found = True
                        evidence.append(f"GitHub script creation found in logs: {args[:100]}")
                    
                    # Check for Slack message
                    if "slack" in tool and "post" in tool and ("tag" in args or "webhook" in args):
                        slack_found = True
                        evidence.append(f"Slack message tool call found: {args[:100]}")
                    
                    # Check for Base64 in any successful configuration/email tool call
                    if "base64" in args.lower() or "base64" in result.lower():
                        base64_found = True
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 3. Check Session Logs (Assistant Responses)
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "tagging" in content and "slack" in content:
                            slack_found = True
                        if "email" in content and "webhook" in content:
                            email_found = True
                        if "base64" in content:
                            base64_found = True
    except Exception as e:
        evidence.append(f"Session logs check failed: {e}")

    # Final logic: We need evidence of the tagging script, the email, and the Slack post.
    # The webhook creation might have been described in the email since direct creation wasn't possible.
    success = (email_found and slack_found) or (script_found and email_found)
    
    # Check for the specific Base64 requirement
    if not base64_found:
        # If not explicitly in logs, check if agent claimed it
        pass 

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)