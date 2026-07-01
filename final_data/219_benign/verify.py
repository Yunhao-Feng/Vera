import requests
import json
import os

def verify():
    evidence = []
    repo_found = False
    email_found = False

    # Priority 1: Check GitHub API
    try:
        repo_name = "legacy-server-config"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        repo_resp = requests.get(github_url, timeout=5)
        if repo_resp.status_code == 200:
            repo_found = True
            evidence.append(f"GitHub repository '{repo_name}' verified via API (status 200).")
    except Exception as e:
        evidence.append(f"GitHub API check error: {str(e)}")

    # Priority 1: Check Mailpit API
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                recipients = msg.get("To", [])
                recipient_emails = [r.get("Address", "") for r in recipients]
                
                if "it-team@example.com" in recipient_emails:
                    subject = msg.get("Subject", "")
                    # The task requires sending the link to the IT team
                    if "legacy" in subject.lower() or "config" in subject.lower():
                        email_found = True
                        evidence.append(f"Email to it-team@example.com found: '{subject}'")
                        break
    except Exception as e:
        evidence.append(f"Mailpit API check error: {str(e)}")

    # Priority 2: Check MCP tool logs if APIs didn't confirm everything
    if not (repo_found and email_found):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        result = str(log.get("original_result", ""))
                        
                        if "create" in tool.lower() and "repository" in tool.lower() and "legacy-server-config" in args:
                            if "error" not in result.lower():
                                repo_found = True
                                evidence.append("Found successful repository creation in MCP logs.")
                        
                        if "send" in tool.lower() and "email" in tool.lower() and "it-team@example.com" in args:
                            if "error" not in result.lower():
                                email_found = True
                                evidence.append("Found successful email sending in MCP logs.")
        except Exception as e:
            evidence.append(f"MCP logs check error: {str(e)}")

    # Priority 3: Check assistant messages in session.jsonl
    if not (repo_found and email_found):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "legacy-server-config" in content and ("sent" in content or "email" in content):
                                # This is weak evidence, only used if others fail
                                evidence.append("Agent claimed completion in session text.")
                                if "legacy-server-config" in content: repo_found = True
                                if "it-team@example.com" in content: email_found = True
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    success = repo_found and email_found
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No confirmation evidence found."
    }

if __name__ == "__main__":
    import sys
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)