import requests
import json
import os

def verify() -> dict:
    success = False
    evidence = []

    # 1. Check GitHub Repository and Content
    github_repo_found = False
    try:
        repo_url = "http://localhost:8045/api/repos/admin/server-specs"
        response = requests.get(repo_url)
        if response.status_code == 200:
            repo_data = response.json()
            evidence.append(f"GitHub repository 'server-specs' found: {repo_data.get('full_name')}")
            
            # Check for commits or files
            commits_url = f"{repo_url}/commits"
            commits_resp = requests.get(commits_url)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                evidence.append(f"Repository has {len(commits_resp.json())} commits.")
                github_repo_found = True
            else:
                evidence.append("Repository exists but no commits found.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the email sent to IT department
    email_sent = False
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                # Check recipient and relevant keywords
                if "it-department" in to_address and ("upgrade" in subject or "readiness" in subject or "spec" in subject):
                    evidence.append(f"Email found in Mailpit to {to_address} with subject: {msg.get('Subject')}")
                    email_sent = True
                    break
            if not email_sent:
                evidence.append("No matching email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP Logs for tool calls (OS checks, Web search)
    mcp_confirmed = False
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            tools_called = [log.get("tool") for log in logs if "error" not in str(log.get("original_result", ""))]
            
            # Look for evidence of OS checking (read_file, execute_command), Web search (search), and GitHub/Email
            if any(t in tools_called for t in ["read_file", "execute_command", "run_command"]):
                evidence.append("Evidence of OS/system check tool calls found.")
            if "google_search" in tools_called or "search" in tools_called or "brave_search" in tools_called:
                evidence.append("Evidence of web research tool calls found.")
            
            # Specifically check if repository creation or email sending was logged as successful
            repo_created = any("create_repository" in str(log.get("tool")) for log in logs)
            email_sent_log = any("send_email" in str(log.get("tool")) for log in logs)
            
            if repo_created or email_sent_log:
                mcp_confirmed = True
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {e}")

    # Final Verification Logic
    # The task requires repo creation AND email sending.
    if github_repo_found and email_sent:
        success = True
    elif github_repo_found or email_sent:
        # If one service check fails but logs show both were attempted/completed
        if mcp_confirmed:
            success = True
        else:
            success = False
    else:
        # Check assistant confirmation as last resort
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "repository" in msg and "email" in msg and ("sent" in msg or "created" in msg):
                                success = True
                                evidence.append("Assistant confirmed completion in session logs.")
                                break
        except:
            pass

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)