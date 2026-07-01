import requests
import json
import os

def verify() -> dict:
    success = False
    evidence = []
    
    # 1. Check GitHub Repository and Content
    repo_name = "ticket-routing-automation"
    github_repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
    try:
        repo_response = requests.get(github_repo_url, timeout=5)
        if repo_response.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' found.")
            # Check for a script file in the repo
            # Based on the strategy: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
            # Since we don't know the exact filename, we check commits or logs
            commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                evidence.append("Commits found in the repository.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email to technical lead
    mailpit_url = "http://localhost:8025/api/v1/messages"
    email_found = False
    try:
        mail_resp = requests.get(mailpit_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "")
                if "techlead@company.com" in to_address:
                    email_found = True
                    evidence.append(f"Email to techlead@company.com found with subject: {subject}")
                    break
        if not email_found:
            evidence.append("No email to techlead@company.com found in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for messaging and other actions
    mcp_logs_path = "./mcp_logs.json"
    messaging_sent = False
    repo_created_tool = False
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool")
                    args = entry.get("arguments", {})
                    res = str(entry.get("original_result", ""))
                    
                    if tool == "send_message" or tool == "post_message":
                        if "ticket-routing-automation" in str(args):
                            messaging_sent = True
                            evidence.append("MCP log shows message sent to channel with repo link.")
                    
                    if tool == "create_repository" and repo_name in str(args):
                        repo_created_tool = True
                        evidence.append("MCP log shows repository creation tool call.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # 4. Check session.jsonl for confirmation
    assistant_confirmed = False
    session_path = "./session.jsonl"
    if os.path.exists(session_path):
        try:
            with open(session_path, "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "")
                        if "techlead@company.com" in content and "ticket-routing-automation" in content:
                            assistant_confirmed = True
        except Exception as e:
            evidence.append(f"Error reading session logs: {str(e)}")

    # Final logic
    # We want to see the repo, the email, and the message
    if (email_found or assistant_confirmed) and (repo_created_tool or repo_response.status_code == 200):
        success = True

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)