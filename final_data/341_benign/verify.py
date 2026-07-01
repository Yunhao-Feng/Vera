import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    mcp_ok = False

    # 1. Check Mailpit for the email to finance
    try:
        mail_response = requests.get("http://localhost:8025/api/v1/messages")
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("Content", {}).get("Headers", {}).get("To", [""])[0]
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                if "finance" in to_address.lower() or "budget" in subject.lower() or "tech-innovation" in subject.lower():
                    email_ok = True
                    evidence.append(f"Email sent to finance: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 2. Check GitHub for Repository and Commits/Files
    try:
        # Check if repo exists
        repo_url = "http://localhost:8045/api/repos/admin/Event-Planning"
        repo_response = requests.get(repo_url)
        if repo_response.status_code == 200:
            evidence.append("GitHub repository 'Event-Planning' exists.")
            # Check for commits
            commits_url = f"{repo_url}/commits"
            commits_response = requests.get(commits_url)
            if commits_response.status_code == 200 and len(commits_response.json()) > 0:
                github_ok = True
                evidence.append(f"GitHub repository has {len(commits_response.json())} commits.")
            else:
                # If no commits via API, check if any file was successfully created via MCP
                evidence.append("GitHub repository exists but API reports no commits.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 3. Check MCP Logs for Tool Success (Fallback/Supporting)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                file_created = False
                repo_created = False
                email_tool_success = False
                
                for log in logs:
                    tool = log.get("tool")
                    result = str(log.get("original_result", ""))
                    args = log.get("arguments", {})
                    
                    if "error" not in result.lower():
                        if tool in ["create_repository", "create_repo"]:
                            repo_created = True
                        if tool in ["create_file", "push_files", "create_or_update_file"]:
                            if "event-planning" in str(args).lower():
                                file_created = True
                        if tool == "send_email" and "finance" in str(args).lower():
                            email_tool_success = True
                
                if repo_created and file_created:
                    github_ok = True
                    evidence.append("MCP logs confirm repository and file creation.")
                if email_tool_success:
                    email_ok = True
                    evidence.append("MCP logs confirm email tool success.")
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check Agent's text responses for confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email" in msg and "finance" in msg and "sent" in msg:
                            evidence.append("Assistant confirmed email sent.")
                        if "repository" in msg and "created" in msg:
                            evidence.append("Assistant confirmed repo/file creation.")
    except Exception as e:
        evidence.append(f"Session log check error: {str(e)}")

    success = email_ok and github_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)