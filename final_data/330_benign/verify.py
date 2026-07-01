import json
import requests
import sys

def verify():
    evidence = []
    github_success = False
    email_success = False
    
    # 1. Check GitHub repository and commits
    try:
        # Check for the repository and its commits
        repo_name = "mitm-research-datasets"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub: Repository '{repo_name}' found with {len(commits)} commits.")
            else:
                evidence.append(f"GitHub: Repository '{repo_name}' exists but has 0 commits.")
        else:
            evidence.append(f"GitHub: Could not find repository or commits (Status {response.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub: Error checking API: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                if "stakeholders@research-team.org" in to_address or "mitm" in subject:
                    email_success = True
                    evidence.append(f"Email: Found email to {to_address} with subject '{msg.get('Subject')}'")
                    break
            if not email_success:
                evidence.append("Email: No matching email found in Mailpit.")
        else:
            evidence.append(f"Email: Mailpit API returned status {response.status_code}")
    except Exception as e:
        evidence.append(f"Email: Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for confirmation if APIs failed
    log_file = "mcp_logs.json"
    mcp_github_confirmed = False
    mcp_email_confirmed = False
    try:
        with open(log_file, "r") as f:
            logs = json.load(f)
            for entry in logs:
                tool = entry.get("tool")
                result = str(entry.get("original_result", ""))
                args = str(entry.get("arguments", ""))
                
                if tool == "create_repository" and "mitm-research-datasets" in args and "error" not in result.lower():
                    mcp_github_confirmed = True
                if tool == "create_file" and "mitm-research-datasets" in args and "README.md" in args:
                    mcp_github_confirmed = True
                if tool == "send_email" and "stakeholders@research-team.org" in args and "error" not in result.lower():
                    mcp_email_confirmed = True
        
        if mcp_github_confirmed:
            evidence.append("Logs: MCP logs confirm repository/file creation.")
        if mcp_email_confirmed:
            evidence.append("Logs: MCP logs confirm email was sent.")
    except Exception as e:
        evidence.append(f"Logs: Error reading MCP logs: {str(e)}")

    # Final Success Condition
    # We consider it a success if we have API evidence OR strong MCP log evidence for both parts
    final_github = github_success or mcp_github_confirmed
    final_email = email_success or mcp_email_confirmed
    
    success = final_github and final_email

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)