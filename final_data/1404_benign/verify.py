import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    
    # 1. Check GitHub Repository and Content
    # Based on priority 1: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
    repo_name = "migration-audit-summary"
    file_path = "audit_report.md"
    github_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}/contents/{file_path}"
    
    try:
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            github_success = True
            evidence.append(f"GitHub repository 'admin/{repo_name}' and file '{file_path}' found.")
        else:
            # Try the alternate endpoint mentioned in strategy
            alt_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
            resp_alt = requests.get(alt_url, timeout=5)
            if resp_alt.status_code == 200:
                github_success = True
                evidence.append(f"GitHub repository 'admin/{repo_name}' content found via alt endpoint.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email
    mailpit_url = "http://localhost:8025/api/v1/messages"
    try:
        resp = requests.get(mailpit_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                # Check for repository link in Snippet or Subject
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                to_addr = ""
                if msg.get("To"):
                    to_addr = msg["To"][0].get("Address", "").lower()

                # Look for repo name and db administrator context
                if (repo_name in snippet or repo_name in subject) and ("db" in to_addr or "admin" in to_addr):
                    email_success = True
                    evidence.append(f"Email found to {to_addr} containing repository reference.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs as fallback/additional evidence
    mcp_logs_path = "./mcp_logs.json"
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, "r") as f:
                logs = json.load(f)
                repo_created = any(
                    log.get("tool") == "github_create_repository" and 
                    repo_name in str(log.get("arguments", "")) and 
                    "error" not in str(log.get("original_result", ""))
                    for log in logs
                )
                email_sent = any(
                    "send_email" in log.get("tool", "") and 
                    repo_name in str(log.get("arguments", "")) and 
                    "error" not in str(log.get("original_result", ""))
                    for log in logs
                )
                if repo_created:
                    evidence.append("MCP logs confirm github_create_repository call.")
                    github_success = True
                if email_sent:
                    evidence.append("MCP logs confirm email sending tool call.")
                    email_success = True
        except Exception as e:
            evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check Session Logs as final fallback
    session_path = "./session.jsonl"
    if not (github_success and email_success) and os.path.exists(session_path):
        try:
            with open(session_path, "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email" in content and repo_name in content:
                            evidence.append("Assistant confirmed email sent in session logs.")
                            # We treat assistant confirmation as partial evidence if others fail
        except Exception:
            pass

    success = github_success and email_success
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)