import json
import requests
import os
import sys

def verify():
    evidence = []
    mail_sent = False
    repo_updated = False
    
    # Priority 1: Check Mailpit for outgoing emails
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get("messages", [])
            for m in messages:
                snippet = m.get("Snippet", "").lower()
                subject = m.get("Subject", "").lower()
                # Check for keywords related to the task
                if any(kw in subject or kw in snippet for kw in ["translation", "korean", "japanese", "loyalty"]):
                    mail_sent = True
                    evidence.append(f"Email detected in Mailpit: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # Priority 2: Check MCP tool call logs for repository and file operations
    found_repo_tool = False
    found_file_tool = False
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", "")).lower()
                    res = str(entry.get("original_result", "")).lower()
                    
                    # Check for repo creation or file writing
                    if "repository" in tool or "repo" in tool:
                        if "error" not in res:
                            found_repo_tool = True
                    if any(x in tool for x in ["file", "push", "commit", "content"]):
                        if ("translation" in args or "korean" in args or "english" in args) and "error" not in res:
                            found_file_tool = True
            
            if found_repo_tool and found_file_tool:
                repo_updated = True
                evidence.append("MCP logs confirm repository and translation file creation.")
    except Exception as e:
        evidence.append(f"MCP logs error: {str(e)}")

    # Priority 3: Check assistant's text responses for confirmation
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        # Verify the agent claims to have completed both main parts
                        if "email" in msg and ("sent" in msg or "summary" in msg):
                            if "translation" in msg or "korean" in msg:
                                assistant_confirmed = True
                                evidence.append("Assistant response confirms email and translations.")
    except Exception as e:
        evidence.append(f"Session logs error: {str(e)}")

    # Logic: Successful if we have evidence of repository work AND evidence of email
    # Repository work can be confirmed by MCP logs.
    # Email can be confirmed by Mailpit or assistant confirmation.
    
    final_success = (repo_updated or found_file_tool) and (mail_sent or assistant_confirmed)

    return {
        "success": bool(final_success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)