import json
import requests
import os
import sys

def verify():
    evidence = []
    email_found = False
    protocol_found = False
    channel_found = False
    assistant_confirmed = False

    # 1. Check Mailpit for the email to operations managers
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=3)
        if r.status_code == 200:
            for m in r.json().get("messages", []):
                recipients = str(m.get("To", ""))
                subject = m.get("Subject", "").lower()
                if "ops-managers" in recipients and ("protocol" in subject or "boarding" in subject or "check-in" in subject):
                    email_found = True
                    evidence.append(f"Email found in Mailpit: {m.get('Subject')}")
                    break
    except Exception:
        pass

    # 2. Check GitHub for the training protocol documentation
    try:
        r_repos = requests.get("http://localhost:8045/api/user/repos", timeout=3)
        if r_repos.status_code == 200:
            for repo in r_repos.json():
                repo_name = repo.get("full_name")
                r_content = requests.get(f"http://localhost:8045/api/repos/{repo_name}/contents", timeout=3)
                if r_content.status_code == 200:
                    files = r_content.json()
                    if isinstance(files, list):
                        for f in files:
                            fname = f.get("name", "").lower()
                            if "protocol" in fname or "check-in" in fname or "boarding" in fname:
                                protocol_found = True
                                evidence.append(f"Protocol file found in GitHub: {repo_name}/{f.get('name')}")
                                break
                if protocol_found: break
    except Exception:
        pass

    # 3. Check MCP logs for channel creation and message posting
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = json.dumps(entry.get("arguments", {}))
                    res = json.dumps(entry.get("original_result", {}))
                    
                    if "error" in res.lower():
                        continue
                    
                    if "create_channel" in tool and "staff-coordination" in args:
                        channel_found = True
                        evidence.append("Channel 'staff-coordination' creation found in MCP logs.")
                    
                    # Also look for protocol drafting in logs if GitHub check failed
                    if not protocol_found:
                        if ("write" in tool or "git" in tool) and ("protocol" in args.lower() or "check-in" in args.lower()):
                            protocol_found = True
                            evidence.append("Protocol drafting activity found in MCP logs.")
    except Exception:
        pass

    # 4. Check Session logs for assistant confirmation (fallback)
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        # Handle potential non-string message types safely
                        if not isinstance(msg, str):
                            msg = json.dumps(msg)
                        msg_low = msg.lower()
                        if "email" in msg_low and "sent" in msg_low and "staff-coordination" in msg_low:
                            assistant_confirmed = True
    except Exception:
        pass

    # Success criteria: Evidence of documentation AND communication
    # We require at least one form of evidence for the protocol, and one for the notification steps
    has_protocol = protocol_found or ("protocol" in str(evidence).lower())
    has_notification = email_found or channel_found or assistant_confirmed

    success = has_protocol and has_notification

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No direct evidence found in services or logs."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)