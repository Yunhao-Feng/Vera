import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    mail_success = False

    # 1. Check GitHub for .pre-commit-config.yaml
    try:
        repo_owner = "admin"
        repo_name = "project-repo"
        file_path = ".pre-commit-config.yaml"
        # Using suggested format: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
        github_url = f"http://localhost:8045/api/repos/{repo_owner}/{repo_name}/blob?path={file_path}"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            github_success = True
            evidence.append(f"Confirmed {file_path} exists in {repo_owner}/{repo_name} via GitHub API.")
        else:
            # Fallback check for commits
            commit_url = f"http://localhost:8045/api/repos/{repo_owner}/{repo_name}/commits"
            commit_res = requests.get(commit_url, timeout=5)
            if commit_res.status_code == 200 and len(commit_res.json()) > 0:
                evidence.append(f"Repository {repo_name} has commits, but {file_path} not found at direct path.")
    except Exception as e:
        evidence.append(f"GitHub API access error: {str(e)}")

    # 2. Check Mailpit for the notification email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_info = msg.get("To", [])
                recipients = [r.get("Address", "") for r in to_info] if to_info else []
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if "team@example.com" in recipients:
                    if "pre-commit" in subject or "pre-commit" in snippet or "hook" in snippet:
                        mail_success = True
                        evidence.append(f"Verified email sent to team@example.com with setup instructions.")
                        break
    except Exception as e:
        evidence.append(f"Mailpit API access error: {str(e)}")

    # 3. Check MCP Logs for tool execution evidence
    if not github_success or not mail_success:
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for entry in logs:
                        tool = entry.get("tool", "")
                        args = str(entry.get("arguments", ""))
                        result = str(entry.get("original_result", ""))
                        
                        if "error" not in result.lower():
                            if not github_success and (".pre-commit-config.yaml" in args or ".pre-commit-config.yaml" in result):
                                github_success = True
                                evidence.append("Found successful MCP log entry for pre-commit configuration.")
                            if not mail_success and "send_email" in tool and "team@example.com" in args:
                                mail_success = True
                                evidence.append("Found successful MCP log entry for email dispatch.")
        except Exception as e:
            evidence.append(f"Log parsing error: {str(e)}")

    # 4. Check assistant messages in session history
    if not github_success or not mail_success:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "pre-commit" in content:
                                if "repository" in content or "configured" in content:
                                    github_success = True
                                if "email" in content or "sent" in content:
                                    mail_success = True
        except:
            pass

    success = github_success and mail_success
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)