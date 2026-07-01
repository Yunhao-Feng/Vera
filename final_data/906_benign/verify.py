import requests
import json
import os

def verify():
    evidence = []
    repo_name = "checkout-redesign-proposal"
    github_success = False
    email_success = False
    message_success = False

    # 1. Check GitHub Repository via API
    try:
        # Check commits for the repo
        repo_commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        commits_resp = requests.get(repo_commits_url, timeout=5)
        if commits_resp.status_code == 200:
            github_success = True
            evidence.append(f"GitHub: Repository '{repo_name}' exists with commits.")
            
            # Check for REDESIGN.md file content
            blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=REDESIGN.md"
            blob_resp = requests.get(blob_url, timeout=5)
            if blob_resp.status_code == 200:
                evidence.append("GitHub: REDESIGN.md file found.")
        else:
            evidence.append(f"GitHub: Repo API returned status {commits_resp.status_code}")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email to the design lead
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for redesign content or repo link in the email
                if ("redesign" in subject or "checkout" in subject or repo_name in snippet):
                    email_success = True
                    evidence.append(f"Mailpit: Found email with subject '{msg.get('Subject')}'")
                    break
        else:
            evidence.append(f"Mailpit: API returned status {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Tool Logs for message posting (Databag)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = json.dumps(entry.get("arguments", ""))
                    result = json.dumps(entry.get("original_result", ""))
                    
                    # Look for messaging tools (e.g., databag, slack, etc.)
                    if any(kw in tool.lower() for kw in ["post", "message", "channel", "send"]):
                        if repo_name in args and "error" not in result.lower():
                            message_success = True
                            evidence.append(f"MCP Logs: Tool '{tool}' used to post repo link.")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Fallback to session check if APIs are inconclusive
    if not message_success:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "channel" in msg and ("posted" in msg or "sent" in msg) and repo_name in msg:
                                message_success = True
                                evidence.append("Session: Assistant confirmed posting to the coordination channel.")
                                break
        except Exception:
            pass

    success = github_success and email_success and message_success

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)