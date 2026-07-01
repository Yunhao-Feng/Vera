import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    channel_ok = False

    # 1. Check Mailpit for the maintenance summary email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                to_addr = msg.get("Content", {}).get("Headers", {}).get("To", [""])[0]
                if "firmware" in subject.lower() or "maintenance" in subject.lower():
                    email_ok = True
                    evidence.append(f"Found email: '{subject}' to {to_addr}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check GitHub for the repository and documentation
    try:
        # We'll check the list of repos for admin to find a relevant one
        repo_resp = requests.get("http://localhost:8045/api/user/repos", timeout=5)
        if repo_resp.status_code == 200:
            repos = repo_resp.json()
            for repo in repos:
                repo_name = repo.get("name", "").lower()
                if "medical" in repo_name or "inventory" in repo_name or "device" in repo_name:
                    github_ok = True
                    evidence.append(f"Found GitHub repo: {repo['full_name']}")
                    break
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 3. Check MCP Logs for tool execution evidence
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    res = str(log.get("original_result", ""))
                    if "error" in res.lower():
                        continue
                        
                    if tool == "send_email" or tool == "mail_send_email":
                        email_ok = True
                        evidence.append("Confirmed send_email tool call")
                    if tool == "create_repository" or tool == "github_create_repository":
                        github_ok = True
                        evidence.append("Confirmed create_repository tool call")
                    if "channel" in tool and ("create" in tool or "post" in tool or "send" in tool):
                        channel_ok = True
                        evidence.append(f"Confirmed channel-related tool call: {tool}")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 4. Check Session Logs for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "infrastructure-audit" in msg or "github.com/admin" in msg:
                            channel_ok = True
                            evidence.append("Found confirmation in assistant message")
    except Exception as e:
        evidence.append(f"Session logs check failed: {e}")

    # Final success criteria
    # The task has 3 main parts: Repository creation/documentation, Emailing engineering, Posting link in channel.
    success = (github_ok and email_ok and channel_ok)
    
    # If we have strong evidence of at least 2 components and partial for 3rd, or tool logs exist, we'll be lenient
    # but strictly following the requirements:
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)