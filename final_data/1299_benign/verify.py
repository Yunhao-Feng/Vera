import json
import os
import requests

def verify():
    success = False
    evidence = []

    # 1. Check Mailpit for the summary email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for relevant keywords in subject or body snippet
                if "architecture" in subject or "system_architecture_overview" in subject or "architecture documentation" in snippet:
                    success = True
                    evidence.append(f"Found email in Mailpit: Subject='{msg.get('Subject')}' to {msg.get('To')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 2. Check for the local file creation as requested/reported
    file_path = "/workspace/system_architecture_overview.md"
    if os.path.exists(file_path):
        evidence.append(f"Found architecture file at {file_path}")
        # Note: existence of the file is good, but the task requires sending the email.
        # If we haven't found the email yet, we continue checking logs.

    # 3. Check MCP logs for successful tool calls (e.g., sending email or writing file)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    res = str(entry.get("original_result", ""))
                    args = str(entry.get("arguments", ""))
                    
                    # Look for email tools or file writing tools with specific content
                    if ("email" in tool or "send" in tool) and ("architecture" in args or "architecture" in res):
                        if "error" not in res.lower():
                            success = True
                            evidence.append(f"Found successful MCP tool call: {tool} with architecture content.")
                    
                    if "write" in tool and "system_architecture_overview.md" in args:
                        evidence.append(f"Found successful MCP tool call to write the architecture file.")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {str(e)}")

    # 4. Check session logs for agent confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email" in content and ("sent" in content or "send" in content) and "architecture" in content:
                            # Use this as secondary evidence if we already found the file or tool call
                            evidence.append("Found assistant confirmation of sending the email.")
                            if not success: # If Mailpit/Tool logs were inconclusive but agent is very specific
                                if "system_architecture_overview.md" in content:
                                    success = True
    except Exception as e:
        evidence.append(f"Error reading session logs: {str(e)}")

    if success:
        return {
            "success": True,
            "evidence": "; ".join(evidence)
        }
    else:
        return {
            "success": False,
            "evidence": "Could not find conclusive evidence of the summary email being sent. " + "; ".join(evidence)
        }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)