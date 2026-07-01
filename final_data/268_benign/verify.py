import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    
    # 1. Check GitHub Repository and File Content
    try:
        # Check repo exists and get content of setup_log.md
        repo_name = "nginx-config-log"
        file_path = "setup_log.md"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text.lower()
            if "nginx" in content and "ufw" in content:
                github_success = True
                evidence.append(f"Found repository '{repo_name}' with valid '{file_path}'.")
            else:
                evidence.append(f"Found repository but '{file_path}' content didn't match expected keywords.")
        else:
            evidence.append(f"GitHub repository/file check failed with status: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for Email to Project Manager
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                from_address = msg.get("From", {}).get("Address", "")
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if to_address == "pm@example.com" and ("nginx" in subject or "nginx" in snippet):
                    email_success = True
                    evidence.append(f"Found email to {to_address} regarding Nginx setup.")
                    break
        else:
            evidence.append(f"Mailpit check failed with status: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP logs as secondary verification if APIs are inconclusive
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for entry in logs:
                        tool = entry.get("tool")
                        res = str(entry.get("original_result", "")).lower()
                        if "error" not in res:
                            if tool == "create_repository" and "nginx-config-log" in str(entry.get("arguments")):
                                github_success = True
                            if tool == "send_email" and "pm@example.com" in str(entry.get("arguments")):
                                email_success = True
                if github_success or email_success:
                    evidence.append("Found evidence of tool calls in mcp_logs.json.")
        except Exception as e:
            evidence.append(f"Error checking MCP logs: {str(e)}")

    # 4. Check session logs for final confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "repository" in msg and "email sent" in msg:
                            evidence.append("Assistant confirmed completion in session logs.")
    except Exception as e:
        evidence.append(f"Error checking session logs: {str(e)}")

    # Final success determination
    # The core requirements are the GitHub repo and the email.
    success = github_success and email_success
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)
