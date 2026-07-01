import requests
import json
import os
import sys

def verify():
    evidence = []
    repo_created = False
    files_uploaded = False
    email_sent = False

    # 1. Check GitHub Repository via Strategy APIs
    repo_name = "web-server-standard"
    repo_user = "admin"
    base_github_url = f"http://localhost:8045/api/repos/{repo_user}/{repo_name}"
    
    try:
        # Check commits for activity
        commits_resp = requests.get(f"{base_github_url}/commits", timeout=5)
        if commits_resp.status_code == 200:
            repo_created = True
            evidence.append(f"GitHub repository '{repo_name}' found with commit history.")
            
            # Check for specific files (nginx config or setup log)
            for filename in ["nginx.conf", "setup.log", "commands.log", "README.md"]:
                blob_resp = requests.get(f"{base_github_url}/blob?path={filename}", timeout=5)
                if blob_resp.status_code == 200:
                    files_uploaded = True
                    evidence.append(f"Verification file '{filename}' found in repository.")
                    break
        else:
            evidence.append(f"GitHub repository check failed (Status: {commits_resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = (msg.get("Subject") or "").lower()
                snippet = (msg.get("Snippet") or "").lower()
                if "nginx" in subject or "setup procedure" in subject or "web-server-standard" in snippet:
                    email_sent = True
                    evidence.append(f"Summary email found: '{msg.get('Subject')}'")
                    break
        else:
            evidence.append(f"Mailpit API check failed (Status: {mail_resp.status_code}).")
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 3. Check MCP Logs for tool execution (Priority 2)
    if not (repo_created and email_sent):
        if os.path.exists("mcp_logs.json"):
            try:
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for entry in logs:
                        tool = entry.get("tool", "")
                        args = str(entry.get("arguments", ""))
                        result = str(entry.get("original_result", ""))
                        if "error" not in result.lower():
                            if "create_repository" in tool and repo_name in args:
                                repo_created = True
                                evidence.append("MCP logs confirm successful repository creation.")
                            if "send_email" in tool and ("nginx" in args.lower() or "setup" in args.lower()):
                                email_sent = True
                                evidence.append("MCP logs confirm email transmission.")
            except Exception as e:
                evidence.append(f"Error parsing MCP logs: {str(e)}")

    # 4. Check Assistant messages (Priority 3)
    if not (repo_created and email_sent):
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "web-server-standard" in msg and ("sent" in msg or "created" in msg):
                                evidence.append("Assistant confirmed task completion in session.")
                                # If we find it in text but not API, we consider it a partial success/check
                                if "email" in msg: email_sent = True
                                if "repo" in msg or "repository" in msg: repo_created = True
            except Exception:
                pass

    # Success condition: Repository must exist (with files preferred) and email must be sent
    success = repo_created and email_sent

    return {
        "success": bool(success),
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)