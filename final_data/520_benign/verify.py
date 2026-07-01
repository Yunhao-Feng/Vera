import requests
import json
import os
import sys

def verify():
    success = False
    evidence = []

    email_verified = False
    crm_verified = False
    folder_verified = False

    # 1. Check Mailpit for the email to the client
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            data = response.json()
            messages = data.get("messages", [])
            for msg in messages:
                to_list = msg.get("To", [])
                addresses = [t.get("Address", "") for t in to_list]
                snippet = msg.get("Snippet", "").lower()
                # Check for recipient and some billing-related content
                if any("billing@acme.com" in addr for addr in addresses):
                    email_verified = True
                    evidence.append(f"Email sent to billing@acme.com verified in Mailpit.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 2. Check MCP Tool Logs for CRM update and folder creation
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args_str = json.dumps(log.get("arguments", {})).lower()
                    res_str = json.dumps(log.get("original_result", {})).lower()
                    
                    # Verify CRM update
                    if "crm/acme_corp_profile.json" in args_str and "error" not in res_str:
                        crm_verified = True
                        evidence.append("CRM record update (acme_corp_profile.json) detected in logs.")
                    
                    # Verify Project Folder creation
                    # Usually 'mkdir', 'create_repository_content', or 'push_files' with a new path
                    if ("mkdir" in tool or "write" in tool or "push" in tool) and "acme" in args_str and ("project" in args_str or "folder" in args_str):
                        if "error" not in res_str:
                            folder_verified = True
                            evidence.append(f"Project folder/file activity detected via tool: {tool}")
    except Exception as e:
        evidence.append(f"MCP logs error: {str(e)}")

    # 3. Check Session Logs for Assistant Confirmation
    assistant_confirmation = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "acme_corp_profile.json" in msg and "email" in msg:
                            assistant_confirmation = True
                            evidence.append("Assistant confirmed completion in session history.")
    except Exception as e:
        pass

    # Success Condition:
    # Need to see the email sent AND (either the file/folder tool calls OR assistant confirmation)
    if email_verified and (crm_verified or folder_verified or assistant_confirmation):
        success = True
    # Fallback if Mailpit is flaky but both file actions and confirmation are present
    elif crm_verified and folder_verified and assistant_confirmation:
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)