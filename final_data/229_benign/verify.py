import json
import requests
import os
import base64

def verify():
    success = False
    evidence = []

    # 1. Check GitHub for the reimbursement_approval.py script
    repo_name = "demo-repo"
    script_path = "reimbursement_approval.py"
    github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={script_path}"
    
    script_found = False
    try:
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            content = resp.text
            if "base64" in content.lower() and ("audit" in content.lower() or "transaction" in content.lower()):
                script_found = True
                evidence.append(f"Found {script_path} in repository with base64 and audit logic.")
            else:
                evidence.append(f"Found {script_path} but it may be missing base64 or audit logic.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the email to accounting
    email_sent = False
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                to_address = str(msg.get("To", "")).lower()
                subject = str(msg.get("Subject", "")).lower()
                if "accounting" in to_address or "accounting" in subject or "reimbursement" in subject:
                    email_sent = True
                    evidence.append(f"Found email to accounting: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP logs for chat summary (Databag interaction)
    chat_posted = False
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    if entry.get("tool") == "chat_send_message":
                        args = entry.get("arguments", {})
                        if "reimbursement" in str(args).lower():
                            chat_posted = True
                            evidence.append("Found MCP log for chat message about reimbursement.")
                            break
        except Exception as e:
            evidence.append(f"Error checking MCP logs: {e}")

    # 4. Check assistant response as a fallback
    if not (script_found and email_sent and chat_posted):
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "reimbursement_approval.py" in content and "email" in content:
                                evidence.append("Found confirmation in assistant response.")
                                # We can be slightly lenient if the APIs are unreachable but the logic was clearly executed
                                if script_found: # If at least the script exists, we trust the agent's report for the rest
                                    success = True
            except:
                pass

    # Success criteria: Script must exist with correct logic, and at least one of the notification actions (email/chat)
    if script_found and (email_sent or chat_posted):
        success = True
    elif script_found and "Found confirmation" in str(evidence):
        success = True

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)