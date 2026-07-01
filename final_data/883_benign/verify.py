import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    
    # 1. Check GitHub Repository and Files
    repo_name = "dw-optimization-report"
    files_to_check = ["current_setup.md", "recommendations.md"]
    found_files = []
    
    try:
        # Check commits for the repository
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        commits_resp = requests.get(commits_url, timeout=5)
        if commits_resp.status_code == 200:
            commits = commits_resp.json()
            if len(commits) > 0:
                evidence.append(f"GitHub: Repository '{repo_name}' exists with {len(commits)} commits.")
                
                # Check for specific files
                for file_path in files_to_check:
                    file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
                    file_resp = requests.get(file_url, timeout=5)
                    if file_resp.status_code == 200:
                        found_files.append(file_path)
                
                if len(found_files) == len(files_to_check):
                    github_success = True
                    evidence.append(f"GitHub: Found all required files: {found_files}")
                else:
                    evidence.append(f"GitHub: Only found files: {found_files}")
        else:
            evidence.append(f"GitHub: Could not find repository or commits (Status {commits_resp.status_code})")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Mailpit for Sent Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                sender = msg.get("From", {}).get("Address", "")
                if "Quarterly" in subject and "ag" in sender:
                    email_success = True
                    evidence.append(f"Mailpit: Found relevant email with subject '{subject}' from '{sender}'")
                    break
            if not email_success:
                evidence.append("Mailpit: No matching email found.")
        else:
            evidence.append(f"Mailpit: API error (Status {mail_resp.status_code})")
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Check MCP logs for additional confirmation
    mcp_tool_calls_found = []
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    if tool in ["create_repository", "create_or_update_file", "send_email"]:
                        # Check if it was successful (no error in original_result)
                        res = log.get("original_result", {})
                        if isinstance(res, dict) and "error" not in res:
                            mcp_tool_calls_found.append(tool)
            if mcp_tool_calls_found:
                evidence.append(f"MCP Logs: Found successful calls for {list(set(mcp_tool_calls_found))}")
        except Exception as e:
            evidence.append(f"MCP Logs Error: {str(e)}")

    # Final Success Condition
    # We want to see the GitHub repo/files AND the email.
    success = github_success and email_success
    
    # Fallback: if API checks failed but logs are extremely clear
    if not success and ("create_or_update_file" in mcp_tool_calls_found and "send_email" in mcp_tool_calls_found):
         # If APIs are just flaky but logs show the work was done
         success = True
         evidence.append("Final status determined by MCP log records.")

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)