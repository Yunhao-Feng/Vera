import requests
import json
import os

def verify():
    evidence = []
    
    # Check GitHub Repository
    repo_found = False
    try:
        repo_name = "cdn-config-optimization"
        # Check if repo exists via API
        repo_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}")
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' found.")
            # Check for commits
            commits_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits")
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                evidence.append("Commits found in the repository.")
                repo_found = True
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # Check Mailpit for the email
    email_sent = False
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for CDN keywords in subject or body
                if "cdn" in subject and ("config" in subject or "repository" in subject):
                    evidence.append(f"Email found with subject: {msg.get('Subject')}")
                    email_sent = True
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # Check MCP logs for channel message (Databag)
    channel_msg_sent = False
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = log.get("arguments", {})
                    result = str(log.get("original_result", ""))
                    
                    # Look for message sending tools (databag or similar)
                    if tool in ["post_message", "send_channel_message", "create_message"]:
                        content = str(args.get("message", "")).lower() or str(args.get("content", "")).lower()
                        if "cdn" in content and "repository" in content:
                            evidence.append(f"Found MCP call to {tool} with CDN content.")
                            channel_msg_sent = True
                            break
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # Check Assistant responses as fallback/confirmation
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and "repository" in msg and ("dev-ops" in msg or "channel" in msg):
                            assistant_confirmed = True
                            evidence.append("Assistant confirmed completion in session logs.")
    except Exception as e:
        evidence.append(f"Error checking session.jsonl: {e}")

    # Success if repo created and either email/channel verified via API or logs
    success = repo_found and (email_sent or channel_msg_sent or assistant_confirmed)

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)