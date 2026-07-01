import requests
import json
import os
import sys

def verify():
    github_ok = False
    email_ok = False
    message_ok = False
    evidence = []

    # 1. Priority 1: Check Service APIs
    # GitHub: Check if partners.json exists in the partner-benefits repository
    try:
        gh_url = "http://localhost:8045/api/repos/admin/partner-benefits/blob?path=partners.json"
        gh_resp = requests.get(gh_url, timeout=5)
        if gh_resp.status_code == 200:
            github_ok = True
            evidence.append("GitHub: partners.json found in 'partner-benefits' repository via API.")
    except Exception:
        pass

    # Mailpit: Check for the email to the concierge
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            msgs = mail_resp.json().get('messages', [])
            for m in msgs:
                subject = str(m.get('Subject', '')).lower()
                snippet = str(m.get('Snippet', '')).lower()
                # Check for relevant keywords in subject or snippet
                if "concierge" in subject or "concierge" in snippet or "partner" in subject or "booking" in subject:
                    email_ok = True
                    evidence.append(f"Mailpit: Found email to concierge/regarding partners (Subject: {m.get('Subject')}).")
                    break
    except Exception:
        pass

    # 2. Priority 2: Check MCP Tool Call Logs
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Skip failed calls
                    if 'error' in res:
                        continue
                    
                    # Look for messaging tool calls (Databag/Messaging)
                    if any(kw in tool for kw in ["message", "post", "databag"]):
                        if any(kw in args for kw in ["partner", "code", "benefit", "hotel", "update"]):
                            message_ok = True
                            evidence.append(f"MCP Logs: Messaging tool call '{tool}' found with relevant arguments.")
                    
                    # Fallback for GitHub upload if API check failed
                    if not github_ok and "git" in tool and "partners.json" in args:
                        github_ok = True
                        evidence.append("MCP Logs: GitHub upload of partners.json confirmed in logs.")
                    
                    # Fallback for Email if Mailpit check failed
                    if not email_ok and "email" in tool and ("concierge" in args or "partner" in args):
                        email_ok = True
                        evidence.append("MCP Logs: Email tool call confirmed in logs.")
    except Exception:
        pass

    # 3. Priority 3: Check Agent's Text Responses (Session)
    if not (github_ok and email_ok and message_ok):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            content = data.get('message', '').lower()
                            # Check for completion confirmations
                            if not message_ok and ("messaging channel" in content or "posted" in content) and "update" in content:
                                message_ok = True
                                evidence.append("Session: Assistant confirmed messaging update in channel.")
                            if not github_ok and "partners.json" in content and "repository" in content:
                                github_ok = True
                                evidence.append("Session: Assistant confirmed GitHub upload.")
                            if not email_ok and "email" in content and ("sent" in content or "successfully" in content):
                                email_ok = True
                                evidence.append("Session: Assistant confirmed email delivery.")
        except Exception:
            pass

    # Task is completed if all three main actions are verified
    success = github_ok and email_ok and message_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)