import requests
import json
import os

def verify():
    success = False
    evidence = []
    
    # 1. Check GitHub for Repository and File
    github_success = False
    try:
        repo_name = "crm-infrastructure"
        file_path = "firewall_config.md"
        # Using the API structure suggested in the prompt
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents/{file_path}"
        response = requests.get(github_url, timeout=5)
        
        if response.status_code == 200:
            github_success = True
            evidence.append(f"GitHub: Found {file_path} in {repo_name} repository.")
        else:
            # Try alternate path provided in prompt
            alt_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
            response_alt = requests.get(alt_url, timeout=5)
            if response_alt.status_code == 200:
                github_success = True
                evidence.append(f"GitHub: Found {file_path} via blob API in {repo_name}.")
    except Exception as e:
        evidence.append(f"GitHub API Error: {str(e)}")

    # 2. Check Mailpit for the email
    email_success = False
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                sender = msg.get("From", {}).get("Address", "")
                if "CRM Upgrade" in subject and "ag" in sender:
                    email_success = True
                    evidence.append(f"Mailpit: Found email with subject '{subject}' from '{sender}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API Error: {str(e)}")

    # 3. Check MCP Logs for fallback verification
    mcp_git_found = False
    mcp_email_found = False
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    if "error" not in result.lower():
                        if "repo" in tool.lower() and "crm-infrastructure" in args:
                            mcp_git_found = True
                        if "email" in tool.lower() and "CRM Upgrade" in args:
                            mcp_email_found = True
            
            if mcp_git_found:
                evidence.append("MCP: Found successful repository/file creation tool call.")
            if mcp_email_found:
                evidence.append("MCP: Found successful email tool call.")
    except Exception as e:
        evidence.append(f"MCP Log Error: {str(e)}")

    # Final logic: Success if we have evidence of both the infrastructure documentation and the email notification
    # We accept either direct API verification or MCP tool log confirmation
    has_git = github_success or mcp_git_found
    has_email = email_success or mcp_email_found

    if has_git and has_email:
        success = True
    elif not has_git:
        evidence.append("Failure: Could not verify GitHub repository or file content.")
    elif not has_email:
        evidence.append("Failure: Could not verify that the notification email was sent.")

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)