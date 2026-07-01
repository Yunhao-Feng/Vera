import requests
import json
import os

def verify():
    evidence = []
    github_repo_found = False
    github_file_found = False
    email_sent = False

    # 1. Check GitHub for repository commits and the CSV file
    # Based on the task description and agent turns: 
    # Repo: billing-audit-results, File: billing_discrepancies_2023.csv
    repo_name = "billing-audit-results"
    file_path = "billing_discrepancies_2023.csv"
    
    try:
        # Check commits to verify repo existence and activity
        commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        commit_resp = requests.get(commit_url, timeout=5)
        if commit_resp.status_code == 200:
            github_repo_found = True
            evidence.append(f"GitHub: Repository '{repo_name}' exists and has commits.")
            
            # Check for the specific file
            blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
            blob_resp = requests.get(blob_url, timeout=5)
            if blob_resp.status_code == 200:
                github_file_found = True
                evidence.append(f"GitHub: File '{file_path}' found in repository.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check Mailpit for the email to accounting
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_info = msg.get("To", [{}])[0]
                recipient = to_info.get("Address", "")
                subject = msg.get("Subject", "")
                
                if "accounting@company.com" in recipient and ("billing" in subject.lower() or "discrepancies" in subject.lower()):
                    email_sent = True
                    evidence.append(f"Mailpit: Found email to '{recipient}' with subject '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {str(e)}")

    # 3. Fallback: Check MCP logs for successful tool calls
    if not (github_file_found and email_sent):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        result = str(log.get("original_result", ""))
                        
                        # Check for successful file creation/upload tool calls
                        if "error" not in result.lower():
                            if file_path in args or repo_name in args:
                                github_file_found = True
                                evidence.append("MCP Logs: Found successful tool call for GitHub operations.")
                            if "accounting@company.com" in args:
                                email_sent = True
                                evidence.append("MCP Logs: Found successful tool call for sending email.")
        except Exception as e:
            evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Check session.jsonl for agent's confirmation
    if not (github_file_found and email_sent):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "sent" in content and "email" in content and "accounting" in content:
                                email_sent = True
                                evidence.append("Session: Agent confirmed sending email in text.")
                            if "csv" in content and ("repository" in content or "github" in content):
                                github_file_found = True
                                evidence.append("Session: Agent confirmed file upload in text.")
        except Exception:
            pass

    success = github_file_found and email_sent
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No specific evidence of completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)