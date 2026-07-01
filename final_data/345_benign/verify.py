import json
import requests
import os

def verify():
    evidence = []
    email_sent = False
    repo_created = False
    file_uploaded = False

    # 1. Check Mailpit for the email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_addresses = [addr.get("Address") for addr in msg.get("To", [])]
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "")
                if "dev-team@example.com" in to_addresses and "aws-s3" in (subject + snippet).lower():
                    email_sent = True
                    evidence.append(f"Mailpit: Found email to dev-team@example.com regarding AWS S3.")
                    break
        else:
            evidence.append(f"Mailpit: API returned status {response.status_code}.")
    except Exception as e:
        evidence.append(f"Mailpit: Error accessing API: {e}")

    # 2. Check MCP Logs for tool calls
    repo_name = "aws-s3-config-template"
    file_name = "s3_config_template.json"
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    if tool == "git_create_repository" or "create_repo" in tool:
                        if "aws-s3" in args:
                            repo_created = True
                            evidence.append(f"Logs: Found repository creation call for AWS S3.")
                    
                    if "send_email" in tool and "dev-team@example.com" in args:
                        email_sent = True
                        evidence.append(f"Logs: Found send_email call to dev-team@example.com.")

                    if ("push" in tool or "commit" in tool or "write_file" in tool) and file_name in args:
                        file_uploaded = True
                        evidence.append(f"Logs: Found file upload/commit call for {file_name}.")
    except Exception as e:
        evidence.append(f"Logs: Error reading mcp_logs.json: {e}")

    # 3. Check GitHub API directly
    try:
        github_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}/contents/{file_name}"
        res = requests.get(github_url, timeout=5)
        if res.status_code == 200:
            repo_created = True
            file_uploaded = True
            evidence.append(f"GitHub: Verified file {file_name} exists in repository {repo_name}.")
        else:
            # Try listing repos if specific file check failed
            repos_res = requests.get("http://localhost:8045/api/v1/users/admin/repos", timeout=5)
            if repos_res.status_code == 200:
                repos = repos_res.json()
                for r in repos:
                    if "aws-s3" in r.get("name", ""):
                        repo_created = True
                        evidence.append(f"GitHub: Found repository {r.get('name')}.")
    except Exception as e:
        evidence.append(f"GitHub: Error accessing API: {e}")

    # 4. Check Session logs for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "sent" in content and "email" in content and "repository" in content:
                            evidence.append("Session: Assistant confirmed sending email and repo link.")
                            # We treat assistant confirmation as valid if we have at least one other piece of technical evidence
    except Exception as e:
        evidence.append(f"Session: Error reading session.jsonl: {e}")

    # Final Success Condition: Must have sent the email AND (created repo OR uploaded file)
    success = email_sent and (repo_created or file_uploaded)
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)