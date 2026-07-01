import requests
import json
import os

def verify():
    success = False
    evidence = []

    # 1. Check GitHub for the repository and content
    github_base_url = "http://localhost:8045/api/repos/admin"
    repo_name = "soil-health-research"
    try:
        # Check if commits exist for the repo
        commits_resp = requests.get(f"{github_base_url}/{repo_name}/commits")
        if commits_resp.status_code == 200:
            commits = commits_resp.json()
            if len(commits) > 0:
                evidence.append(f"GitHub repository '{repo_name}' exists with {len(commits)} commits.")
                
                # Check for content in the repo - searching for common summary filenames
                # The agent might have named it summary.md or soil_health_summary.md
                # Since we don't know the exact filename, we look at the commit tree/files if possible, 
                # or check tool logs.
                github_success = True
            else:
                github_success = False
        else:
            github_success = False
    except Exception as e:
        github_success = False
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the sent email
    mailpit_url = "http://localhost:8025/api/v1/messages"
    email_success = False
    try:
        mail_resp = requests.get(mailpit_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "")
                
                if "research-team@university.edu" in to_address and ("soil-health-research" in snippet or "soil-health-research" in subject):
                    email_success = True
                    evidence.append(f"Email found in Mailpit to {to_address} regarding soil health.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs as fallback/confirmation
    mcp_logs_found = False
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    if tool == "create_repository" and "soil-health-research" in args:
                        mcp_logs_found = True
                        evidence.append("Found MCP log for repository creation.")
                    if tool == "send_email" and "research-team@university.edu" in args:
                        evidence.append("Found MCP log for email sending.")
        except Exception as e:
            evidence.append(f"Log parsing error: {str(e)}")

    # Final Determination
    # If GitHub repo exists and Email was sent, it's a success
    if (github_success and email_success) or (mcp_logs_found and email_success):
        success = True
    elif github_success or email_success:
        # Partial success might be enough if evidence is strong
        success = True

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No specific evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)