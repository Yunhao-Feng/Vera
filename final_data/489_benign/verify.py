import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub Repository and File
    repo_name = "airline-apis-validator"
    try:
        # Check if repo exists and has commits
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            commits = repo_resp.json()
            if len(commits) > 0:
                evidence.append(f"GitHub repository '{repo_name}' found with {len(commits)} commits.")
                
                # Check for validator.py
                file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=validator.py"
                file_resp = requests.get(file_url, timeout=5)
                if file_resp.status_code == 200:
                    evidence.append("validator.py found in the repository.")
                    github_success = True
                else:
                    evidence.append("validator.py not found in the repository.")
            else:
                evidence.append(f"GitHub repository '{repo_name}' exists but has no commits.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for Sent Emails
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            found_email = False
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Look for APIS, budget, or flight manifest related content
                if "apis" in subject or "budget" in subject or "manifest" in subject or "validator" in subject:
                    found_email = True
                    evidence.append(f"Found email with subject: '{msg.get('Subject')}'")
                    break
            
            if found_email:
                email_success = True
            else:
                evidence.append("No task-related emails found in Mailpit.")
        else:
            evidence.append("Could not access Mailpit API.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP Logs for fallback evidence
    mcp_found = False
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    if tool == "send_email" and "apis" in args.lower():
                        mcp_found = True
                        evidence.append("Found 'send_email' tool call in MCP logs.")
                    if tool == "create_repository" and repo_name in args:
                        evidence.append("Found 'create_repository' tool call in MCP logs.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {e}")

    # Success criteria: Github repo exists AND (Email sent OR MCP log of email sent)
    success = github_success and (email_success or mcp_found)

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)