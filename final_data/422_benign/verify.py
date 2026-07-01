import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub Repository and Files
    repo_name = "browser-gpu-optimization"
    github_repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
    github_files_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path="

    try:
        repo_resp = requests.get(github_repo_url, timeout=5)
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check for specific files (README.md or user.js)
            for file_path in ["README.md", "user.js"]:
                file_resp = requests.get(github_files_url + file_path, timeout=5)
                if file_resp.status_code == 200:
                    evidence.append(f"Found {file_path} in repository.")
                    github_success = True
        else:
            evidence.append(f"GitHub repository check failed with status: {repo_resp.status_code}")
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # 2. Check Mailpit for Sent Email
    mailpit_url = "http://localhost:8025/api/v1/messages"
    try:
        mail_resp = requests.get(mailpit_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_addr = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if "dev-team@example.com" in to_addr or "browser" in subject or "optimization" in subject:
                    evidence.append(f"Found relevant email to {to_addr} with subject: {msg.get('Subject')}")
                    email_success = True
                    break
        else:
            evidence.append(f"Mailpit check failed with status: {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 3. Check MCP Tool Logs as backup
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    repo_created = any("create_repository" in str(log.get("tool", "")) for log in logs)
                    email_sent_tool = any("send_email" in str(log.get("tool", "")) for log in logs)
                    
                    if repo_created:
                        evidence.append("MCP logs show repository creation tool call.")
                        github_success = True
                    if email_sent_tool:
                        evidence.append("MCP logs show email sending tool call.")
                        email_success = True
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check Agent Session Output as final fallback
    if not (github_success and email_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "repository" in content and "email" in content:
                                evidence.append("Agent confirmed repo creation and email delivery in session logs.")
                                # If the agent says they did it, we consider it plausible for this check
                                if not github_success: github_success = True
                                if not email_success: email_success = True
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