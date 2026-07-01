import json
import requests
import os

def verify():
    evidence = []
    email_found = False
    repo_found = False
    post_found = False

    # 1. Check Mailpit for the configuration guide email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                if "Configuration Guide" in subject:
                    email_found = True
                    evidence.append(f"Found email in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check GitHub for the repository
    try:
        # First list repositories for user 'admin'
        repos_resp = requests.get("http://localhost:8045/api/repos/admin", timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            for repo in repos:
                repo_name = repo.get("name", "").lower()
                if "monitoring" in repo_name or "dashboard" in repo_name:
                    repo_found = True
                    evidence.append(f"Found GitHub repository: {repo_name}")
                    break
    except Exception as e:
        evidence.append(f"GitHub API check failed: {e}")

    # 3. Check MCP logs for tool calls if API checks were inconclusive
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    if "send_email" in tool and "Configuration Guide" in args:
                        email_found = True
                        evidence.append("Email tool call found: send_email")
                    if "create_repository" in tool or "create_repo" in tool:
                        repo_found = True
                        evidence.append(f"Repository tool call found: {tool}")
                    if "post_message" in tool or "send_message" in tool:
                        if "engineering" in args or "status update" in args.lower():
                            post_found = True
                            evidence.append(f"Status update tool call found: {tool}")
        except Exception as e:
            evidence.append(f"MCP log check failed: {e}")

    # 4. Check session.jsonl for assistant confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "#engineering" in content or "status update" in content:
                            post_found = True
                            evidence.append("Assistant confirmed status update in session.")
        except Exception as e:
            evidence.append(f"Session log check failed: {e}")

    # The task requires: Research, Repo, Email, Status Update.
    # Research is implicit in the guide/repo creation.
    success = email_found and repo_found and post_found

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)