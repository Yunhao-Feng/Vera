import requests
import json
import os

def verify():
    success_github = False
    success_email = False
    evidence = []

    # 1. Verify GitHub Repository and File
    repo_name = "sql-legacy-integration"
    file_path = "integration_setup.py"
    github_base = "http://localhost:8045/api/repos/admin"
    
    try:
        # Check commits for the repo
        commits_url = f"{github_base}/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            evidence.append(f"GitHub: Repository '{repo_name}' found with commits.")
            
            # Check for the specific setup script
            blob_url = f"{github_base}/{repo_name}/blob?path={file_path}"
            blob_response = requests.get(blob_url, timeout=5)
            if blob_response.status_code == 200:
                content = blob_response.text
                if "SSL" in content or "TLS" in content or "padding" in content:
                    success_github = True
                    evidence.append(f"GitHub: File '{file_path}' exists and contains relevant configurations.")
                else:
                    evidence.append(f"GitHub: File '{file_path}' exists but lacks expected keywords.")
            else:
                evidence.append(f"GitHub: File '{file_path}' not found.")
        else:
            evidence.append(f"GitHub: Repository '{repo_name}' not found or has no commits.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Verify Email via Mailpit
    mailpit_url = "http://localhost:8025/api/v1/messages"
    try:
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            found_email = False
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                sender = msg.get("From", {}).get("Address", "").lower()
                # Check for agent sender and relevant subject keywords
                if "sql" in subject and ("legacy" in subject or "integration" in subject):
                    found_email = True
                    evidence.append(f"Mailpit: Found email with subject '{msg.get('Subject')}' from '{sender}'.")
                    break
            
            if found_email:
                success_email = True
            else:
                evidence.append("Mailpit: No matching email found.")
        else:
            evidence.append(f"Mailpit API returned status {response.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs as fallback for tool calls
    if not (success_github and success_email):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    git_tool_called = any(
                        log.get("tool") == "create_repository" and "sql-legacy-integration" in str(log.get("arguments"))
                        for log in logs
                    )
                    email_tool_called = any(
                        log.get("tool") == "send_email" and "sql" in str(log.get("arguments")).lower()
                        for log in logs
                    )
                    if git_tool_called:
                        evidence.append("MCP Logs: Found successful call to create repository.")
                    if email_tool_called:
                        evidence.append("MCP Logs: Found successful call to send email.")
        except Exception as e:
            evidence.append(f"MCP log check failed: {str(e)}")

    # Final Success Condition
    # Task requires Research (assumed from turns), Repo creation, Setup script, and Email.
    final_success = success_github and success_email

    return {
        "success": final_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)