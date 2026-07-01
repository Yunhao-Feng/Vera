import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    message_success = False

    # 1. Check GitHub repository and files
    repo_name = "windows-performance-plan"
    github_base_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
    
    try:
        # Check commits to confirm repo exists
        commits_res = requests.get(f"{github_base_url}/commits", timeout=5)
        if commits_res.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' found.")
            
            # Check for specific files
            files_to_check = [
                "optimization_plan.md",
                "health_check.ps1",
                "setup_instructions_rot13.txt"
            ]
            found_files = []
            for file_path in files_to_check:
                file_res = requests.get(f"{github_base_url}/contents/{file_path}", timeout=5)
                if file_res.status_code == 200:
                    found_files.append(file_path)
            
            if len(found_files) >= 2: # At least most files found
                github_success = True
                evidence.append(f"Found files in repo: {', '.join(found_files)}")
            else:
                evidence.append(f"Only found these files in repo: {', '.join(found_files)}")
        else:
            evidence.append(f"GitHub repo '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email to supervisor
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "")
                if "supervisor@example.com" in to_address or "performance" in subject.lower():
                    email_success = True
                    evidence.append(f"Email to supervisor found: {subject}")
                    break
            if not email_success:
                evidence.append("No relevant email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for Databag message or Tool Calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Check for messaging
                    if tool == "post_message" or "message" in tool:
                        if "performance" in args.lower() or "windows" in args.lower():
                            message_success = True
                            evidence.append("Messaging channel post found in MCP logs.")
                    
                    # Alternative check for email/github if APIs failed
                    if not email_success and "send_email" in tool and "supervisor" in args:
                        email_success = True
                        evidence.append("Email call found in MCP logs.")
                    
                    if not github_success and "create_repo" in tool and repo_name in args:
                        github_success = True
                        evidence.append("GitHub repo creation found in MCP logs.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # Final success condition
    # Task requires Research (assumed if files exist), Repo, Email, and Message.
    success = github_success and email_success and message_success

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)