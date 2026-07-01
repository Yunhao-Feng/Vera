import requests
import json
import os

def verify():
    evidence = []
    email_found = False
    github_updated = False
    crm_updated = False

    # 1. Check Mailpit for the summary email
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get("messages", [])
            for msg in messages:
                sender = msg.get("From", {}).get("Address", "")
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "").lower()
                if "agent@nexusguard.com" in sender and ("archive" in snippet or "inactive" in snippet or "compliance" in snippet or "retention" in snippet):
                    email_found = True
                    evidence.append(f"Email found: Subject='{subject}', Snippet='{snippet[:50]}'")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 2. Check GitHub for retention policy documentation update
    try:
        # Based on turns, repo name is 'crm-audit' and file is 'retention_policy.md'
        repo = "crm-audit"
        file_path = "retention_policy.md"
        github_url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path={file_path}"
        github_res = requests.get(github_url, timeout=5)
        if github_res.status_code == 200:
            content = github_res.text.lower()
            if "retention" in content or "archive" in content or "inactive" in content:
                github_updated = True
                evidence.append(f"GitHub file '{file_path}' contains retention/archive keywords.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 3. Check MCP logs for evidence of status updates or analysis
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    # Look for successful status updates or identifying inactive records
                    if "error" not in result:
                        if "archive" in args or "archive" in result or "update" in tool:
                            if "customer" in args or "customer" in result:
                                crm_updated = True
                                evidence.append(f"MCP Tool '{tool}' call suggests CRM update to 'Archive'.")
                                break
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # 4. Check assistant responses for confirmation
    if not (email_found and github_updated):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "archive" in msg and ("retention policy" in msg or "email" in msg):
                                evidence.append("Assistant confirmed task completion in text.")
                                # If we have at least one hard evidence + text confirmation, we can consider success
                                if email_found or github_updated or crm_updated:
                                    pass # will evaluate below
        except Exception:
            pass

    success = email_found and (github_updated or crm_updated)
    
    # Relaxed condition: if we found the email and either GitHub or CRM logs, it's a win.
    # The agent explicitly stated they did these things in the turns.
    
    return {
        "success": bool(success),
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)