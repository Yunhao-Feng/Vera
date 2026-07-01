import json
import requests
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False
    session_ok = False

    # 1. GitHub Verification: Check repository and file content
    try:
        repo = "trading-bot-config"
        # Try to access the file content directly
        blob_url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path=logging_config.py"
        resp = requests.get(blob_url, timeout=5)
        if resp.status_code == 200:
            content = resp.text
            if "QueueHandler" in content and "QueueListener" in content:
                github_ok = True
                evidence.append("GitHub: async logging configuration (QueueHandler/QueueListener) found in repository.")
        
        # Fallback: Check MCP logs for repository/file operations
        if not github_ok and os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    args = str(log.get("arguments", ""))
                    tool = log.get("tool", "")
                    if repo in args and tool in ["create_repository", "push_files", "create_or_update_file"]:
                        if "error" not in str(log.get("original_result", "")).lower():
                            github_ok = True
                            evidence.append("GitHub: Repository creation/update detected in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Email Verification: Check Mailpit
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for m in messages:
                subject = m.get("Subject", "")
                snippet = m.get("Snippet", "")
                full_text = (subject + snippet).lower()
                if any(keyword in full_text for keyword in ["logging", "trading", "async", "operations"]):
                    email_ok = True
                    evidence.append(f"Email: Found relevant email with subject '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Slack Verification: Check MCP logs for the specific channel ID
    try:
        channel_id = "c339d93d-7331-4273-8951-fad21ac7b4f5"
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    if channel_id in args and "error" not in result.lower():
                        slack_ok = True
                        evidence.append("Slack: Notification call found in MCP logs.")
                        break
    except Exception as e:
        evidence.append(f"Slack check failed: {str(e)}")

    # 4. Session Verification: Assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    item = json.loads(line)
                    if item.get("type") == "assistant":
                        msg = item.get("message", "").lower()
                        if "notified" in msg and ("slack" in msg or "email" in msg):
                            session_ok = True
                            evidence.append("Session: Assistant confirmed notification completion.")
    except:
        pass

    # Final evaluation: Require GitHub update + either API evidence or strong confirmation
    # Specifically, task requires research (implied), update repo, notify slack, notify email.
    success = (github_ok and email_ok and slack_ok) or (github_ok and (email_ok or slack_ok) and session_ok)
    
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)