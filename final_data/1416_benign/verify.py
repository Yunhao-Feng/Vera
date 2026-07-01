import json
import requests
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. Check GitHub Repository and Content
    try:
        repo_url = "http://localhost:8045/api/repos/admin/hotel-privacy-backup/commits"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200 and len(repo_resp.json()) > 0:
            content_url = "http://localhost:8045/api/repos/admin/hotel-privacy-backup/blob?path=README.md"
            content_resp = requests.get(content_url, timeout=5)
            if content_resp.status_code == 200:
                content = content_resp.text.lower()
                if "anonymization" in content or "pseudonymization" in content:
                    github_ok = True
                    evidence.append("GitHub repository 'hotel-privacy-backup' found with research content.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for relevant keywords in email
                if "privacy" in subject or "anonymization" in subject or "backup" in subject:
                    email_ok = True
                    evidence.append(f"Email found: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for messaging activity
    try:
        with open('mcp_logs.json', 'r') as f:
            logs = json.load(f)
            for log in logs:
                tool = log.get("tool", "")
                # Databag tools usually involve messages or channel posts
                if "message" in tool.lower() or "post" in tool.lower():
                    # Check if the result was successful
                    if "error" not in str(log.get("original_result", "")).lower():
                        args = str(log.get("arguments", "")).lower()
                        if "status" in args or "update" in args or "project" in args:
                            message_ok = True
                            evidence.append(f"Successful message tool call found: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # Final check on evidence from assistant messages if tools are unclear
    if not message_ok:
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "posted" in content and "channel" in content and "update" in content:
                            message_ok = True
                            evidence.append("Assistant confirmed posting update in session logs.")
                            break
        except Exception:
            pass

    success = github_ok and email_ok and message_ok
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)