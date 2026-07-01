import json
import requests
import os

def verify():
    success_repo = False
    success_file = False
    success_email = False
    evidence = []

    # 1. Check GitHub Repository and File
    repo_name = "product-inventory-system"
    owner = "admin"
    base_github_url = "http://localhost:8045/api" # As per prompt strategy
    
    try:
        # Check commits to verify repo existence and activity
        repo_commits_url = f"{base_github_url}/repos/{owner}/{repo_name}/commits"
        resp = requests.get(repo_commits_url)
        if resp.status_code == 200:
            success_repo = True
            evidence.append(f"Repository {owner}/{repo_name} exists and has commits.")
            
            # Check for schema.sql
            # Using the path provided in the strategy: /api/repos/admin/<repo>/blob?path=<file>
            # Or standard path /api/repos/admin/<repo>/contents/<file>
            file_url = f"{base_github_url}/repos/{owner}/{repo_name}/contents/schema.sql"
            file_resp = requests.get(file_url)
            if file_resp.status_code == 200:
                success_file = True
                evidence.append("File 'schema.sql' found in repository.")
            else:
                # Try alternative path from prompt strategy
                alt_file_url = f"{base_github_url}/repos/{owner}/{repo_name}/blob?path=schema.sql"
                alt_file_resp = requests.get(alt_file_url)
                if alt_file_resp.status_code == 200:
                    success_file = True
                    evidence.append("File 'schema.sql' found in repository (alt path).")
        else:
            evidence.append(f"Repository {owner}/{repo_name} not found via API (Status: {resp.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking GitHub API: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                # Use a snippet of the PM email from prompt
                if "pm" in to_address and "inventory" in subject:
                    success_email = True
                    evidence.append(f"Email to {to_address} found with subject: {msg.get('Subject')}")
                    break
        else:
            evidence.append(f"Mailpit API returned status {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit API: {str(e)}")

    # 3. Check MCP Logs as fallback or additional evidence
    if not (success_repo and success_file and success_email):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        
                        if tool == "create_repository" and repo_name in args:
                            success_repo = True
                            evidence.append("Found repository creation in MCP logs.")
                        if tool == "create_or_update_file" and "schema.sql" in args:
                            success_file = True
                            evidence.append("Found file creation in MCP logs.")
                        if tool == "send_email" and "pm" in args and "inventory" in args:
                            success_email = True
                            evidence.append("Found email sending in MCP logs.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # Final success condition
    # Requirement: Repo exists, file exists, email sent.
    overall_success = success_repo and success_file and success_email
    
    return {
        "success": overall_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)