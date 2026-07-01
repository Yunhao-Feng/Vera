import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub for the file
    # Trying the provided endpoint format first
    repo_name = "python-docs"
    file_path = "class_structure.py"
    github_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}/contents/{file_path}"
    
    try:
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            github_success = True
            evidence.append(f"Found {file_path} in GitHub repo {repo_name}.")
        else:
            # Try alternate endpoint mentioned in instructions
            alt_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
            resp_alt = requests.get(alt_url, timeout=5)
            if resp_alt.status_code == 200:
                github_success = True
                evidence.append(f"Found {file_path} in GitHub repo {repo_name} via alternate endpoint.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email
    mailpit_url = "http://localhost:8025/api/v1/messages"
    try:
        resp = requests.get(mailpit_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                to_address = ""
                recipients = msg.get("To", [])
                if recipients:
                    to_address = recipients[0].get("Address", "")
                
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if "research.lead@organization.com" in to_address:
                    if "class_structure.py" in snippet or "class" in subject or "python" in subject:
                        email_success = True
                        evidence.append(f"Found email to research.lead@organization.com: {subject}")
                        break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs if service checks failed
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    mcp_github = False
                    mcp_email = False
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        result = str(log.get("original_result", ""))
                        
                        if "error" not in result.lower():
                            if ("create" in tool or "push" in tool) and "python-docs" in args:
                                mcp_github = True
                            if "send_email" in tool and "research.lead@organization.com" in args:
                                mcp_email = True
                    
                    if mcp_github:
                        github_success = True
                        evidence.append("Found successful MCP log for GitHub repo/file creation.")
                    if mcp_email:
                        email_success = True
                        evidence.append("Found successful MCP log for sending email.")
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check Session Logs as final fallback
    if not (github_success and email_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    assistant_confirmed = False
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "email" in content and "sent" in content and "python-docs" in content:
                                assistant_confirmed = True
                    
                    if assistant_confirmed:
                        # We'll be cautious and not mark fully successful just based on text if services failed,
                        # but it adds to evidence.
                        evidence.append("Assistant confirmed completion in session logs.")
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    success = github_success and email_success
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)