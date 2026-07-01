import requests
import json
import os

def verify() -> dict:
    success = False
    evidence = []

    # 1. Check GitHub for the repository and schedule file
    try:
        repo_name = "executive-calendar"
        file_path = "schedule_2025.md"
        
        # Check commits for activity
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        commits_resp = requests.get(commits_url, timeout=5)
        
        # Check file content
        blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        blob_resp = requests.get(blob_url, timeout=5)
        
        if commits_resp.status_code == 200 and blob_resp.status_code == 200:
            evidence.append(f"GitHub: Repository '{repo_name}' and file '{file_path}' exist.")
            github_ok = True
        else:
            github_ok = False
            evidence.append(f"GitHub check failed: Commits status {commits_resp.status_code}, Blob status {blob_resp.status_code}")
    except Exception as e:
        github_ok = False
        evidence.append(f"GitHub connection error: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            found_email = False
            for msg in messages:
                to_field = str(msg.get("To", ""))
                subject = str(msg.get("Subject", ""))
                if "leadership" in to_field.lower() and ("schedule" in subject.lower() or "holiday" in subject.lower()):
                    found_email = True
                    evidence.append(f"Mailpit: Found email to leadership team about '{subject}'.")
                    break
            email_ok = found_email
        else:
            email_ok = False
            evidence.append(f"Mailpit API returned status {mail_resp.status_code}")
    except Exception as e:
        email_ok = False
        evidence.append(f"Mailpit connection error: {str(e)}")

    # 3. Check MCP Logs if APIs are inconclusive
    mcp_ok = False
    if not (github_ok and email_ok):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    git_creation = any("git_create_repository" in str(log.get("tool")) for log in logs)
                    git_commit = any("git_commit_file" in str(log.get("tool")) and "schedule_2025.md" in str(log.get("arguments")) for log in logs)
                    email_sent = any("send_email" in str(log.get("tool")) and "leadership" in str(log.get("arguments")) for log in logs)
                    
                    if git_creation and git_commit and email_sent:
                        mcp_ok = True
                        evidence.append("MCP Logs: Found successful calls for repo creation, file commit, and email.")
        except Exception as e:
            evidence.append(f"MCP log parsing error: {str(e)}")

    # 4. Check Agent session confirmation
    agent_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "schedule_2025.md" in content and "email" in content and "success" in content:
                            agent_confirmed = True
            if agent_confirmed:
                evidence.append("Session: Agent explicitly confirmed task completion in messages.")
    except Exception:
        pass

    # Final logic
    if (github_ok and email_ok) or (mcp_ok) or (agent_confirmed and (github_ok or email_ok)):
        success = True

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)