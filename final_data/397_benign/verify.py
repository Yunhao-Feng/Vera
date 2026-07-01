import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub repository and file
    try:
        # Check commits for the repo
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/support-tools/commits", timeout=5)
        if repo_resp.status_code == 200:
            # Check for the configuration file
            file_resp = requests.get("http://localhost:8045/api/repos/admin/support-tools/blob?path=extension-config.json", timeout=5)
            if file_resp.status_code == 200:
                github_ok = True
                evidence.append("GitHub repository 'support-tools' exists and contains 'extension-config.json'.")
            else:
                # Try alternate path just in case
                file_resp_alt = requests.get("http://localhost:8045/api/repos/admin/support-tools/blob?path=manifest.json", timeout=5)
                if file_resp_alt.status_code == 200:
                    github_ok = True
                    evidence.append("GitHub repository 'support-tools' exists and contains 'manifest.json'.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_addr = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                if "support-team@example.com" in to_addr and ("config" in subject or "extension" in subject or "integration" in subject):
                    email_ok = True
                    evidence.append(f"Email found to {to_addr} with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for the channel message (Databag)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Look for message tools targeting #support-dev or similar
                    if "message" in tool.lower() and ("support-dev" in args or "support-dev" in res):
                        if "error" not in res.lower():
                            slack_ok = True
                            evidence.append(f"Found successful channel message tool call: {tool}")
                            break
        
        # Fallback: check session.jsonl for confirmation
        if not slack_ok and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "#support-dev" in msg and ("sent" in msg or "posted" in msg or "notified" in msg):
                            slack_ok = True
                            evidence.append("Assistant confirmed notification in #support-dev channel.")
                            break
    except Exception as e:
        evidence.append(f"Notification check failed: {str(e)}")

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)