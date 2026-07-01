import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. Check GitHub repository and commits
    try:
        repo_name = "unicode-standards-docs"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub repository '{repo_name}' exists with {len(commits)} commits.")
        
        # Also check for file content/existence
        file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
        file_resp = requests.get(file_url, timeout=5)
        if file_resp.status_code == 200:
            files = file_resp.json()
            if any("guide" in f['name'].lower() or "unicode" in f['name'].lower() or "README" in f['name'] for f in files):
                evidence.append("Configuration guide/documentation file found in repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "unicode" in subject or "unicode" in snippet or "repository" in snippet:
                    email_ok = True
                    evidence.append(f"Email found with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Tool Logs for messaging (Databag)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Look for messaging tool calls
                    if "message" in tool.lower() or "post" in tool.lower():
                        if "unicode-standards-docs" in args or "github.com" in args or "http" in args:
                            if "error" not in result.lower():
                                message_ok = True
                                evidence.append(f"Messaging tool '{tool}' call found in logs.")
                                break
        
        # If not in logs, check session assistant responses as fallback
        if not message_ok and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "posted" in msg and "link" in msg and "channel" in msg:
                            message_ok = True
                            evidence.append("Assistant confirmed posting the link to the messaging channel.")
                            break
    except Exception as e:
        evidence.append(f"Log check failed: {str(e)}")

    success = github_ok and email_ok and message_ok
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)