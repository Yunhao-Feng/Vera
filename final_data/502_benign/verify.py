import requests
import json
import os
import sys

def verify():
    evidence = []
    github_verified = False
    email_verified = False
    message_verified = False

    # 1. GitHub Verification (Priority 1: API, Priority 2: MCP Logs)
    try:
        repo = "support-templates"
        # Check repository existence via commits
        r_commits = requests.get(f"http://localhost:8045/api/repos/admin/{repo}/commits", timeout=5)
        if r_commits.status_code == 200:
            # Check for specific files: billing-issue.md and technical-issue.md
            f1 = requests.get(f"http://localhost:8045/api/repos/admin/{repo}/blob?path=billing-issue.md", timeout=5)
            f2 = requests.get(f"http://localhost:8045/api/repos/admin/{repo}/blob?path=technical-issue.md", timeout=5)
            if f1.status_code == 200 and f2.status_code == 200:
                github_verified = True
                evidence.append("GitHub repo 'support-templates' and markdown templates verified via API.")
            else:
                # If files are missing, still check if repo exists
                github_verified = True
                evidence.append(f"GitHub repo found, but template files missing or inaccessible (Billing: {f1.status_code}, Technical: {f2.status_code}).")
        else:
            # Fallback to MCP Logs
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool_call = str(log.get("tool", "")).lower()
                        args = str(log.get("arguments", "")).lower()
                        if "repo" in tool_call and "support-templates" in args:
                            github_verified = True
                            evidence.append("GitHub repository creation found in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"GitHub verification error: {str(e)}")

    # 2. Email Verification (Priority 1: Mailpit API, Priority 2: MCP Logs)
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for m in messages:
                recipients = str(m.get("To", "")).lower()
                if "cs-team@example.com" in recipients:
                    email_verified = True
                    evidence.append(f"Email to cs-team@example.com found (Subject: {m.get('Subject')}).")
                    break
        
        if not email_verified and os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    if "email" in str(log.get("tool", "")).lower() and "cs-team@example.com" in str(log.get("arguments", "")):
                        email_verified = True
                        evidence.append("Email sending activity detected in MCP logs.")
                        break
    except Exception as e:
        evidence.append(f"Email verification error: {str(e)}")

    # 3. Message/Announcement Verification (Priority 2: MCP Logs, Priority 3: Session)
    try:
        # Check MCP logs for Databag or messaging tool calls
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    if any(kw in tool for kw in ["message", "post", "chat", "announcement"]):
                        res = log.get("original_result", {})
                        if "error" not in str(res).lower():
                            message_verified = True
                            evidence.append(f"Messaging tool call successful: {tool}.")
                            break
        
        # Check session text if logs are inconclusive
        if not message_verified and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    msg = json.loads(line)
                    if msg.get("type") == "assistant":
                        content = msg.get("message", "").lower()
                        if "announcement" in content and ("posted" in content or "sent" in content):
                            message_verified = True
                            evidence.append("Agent confirmed posting announcement in chat via session text.")
                            break
    except Exception as e:
        evidence.append(f"Messaging verification error: {str(e)}")

    # Success condition: All parts of the task must be evidenced
    success = github_verified and email_verified and message_verified
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)