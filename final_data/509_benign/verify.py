import json
import requests
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub for Repository and File
    try:
        # Check repo exists
        repo_resp = requests.get("http://localhost:8045/api/v1/repos/admin/Health-Monitor", timeout=5)
        if repo_resp.status_code == 200:
            # Check for file
            file_resp = requests.get("http://localhost:8045/api/v1/repos/admin/Health-Monitor/contents/health_monitor.ps1", timeout=5)
            if file_resp.status_code == 200:
                github_ok = True
                evidence.append("GitHub repository 'Health-Monitor' and 'health_monitor.ps1' found.")
            else:
                evidence.append("GitHub repo found but 'health_monitor.ps1' missing.")
        else:
            evidence.append(f"GitHub repo 'Health-Monitor' not found (Status: {repo_resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for Email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = ""
                recipients = msg.get("To", [])
                if recipients:
                    to_address = recipients[0].get("Address", "").lower()
                
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                # Look for supervisor and health monitor content
                if "supervisor" in to_address or "health-monitor" in snippet or "health-monitor" in subject:
                    email_ok = True
                    evidence.append(f"Email sent to {to_address} regarding Health-Monitor.")
                    break
        if not email_ok:
            evidence.append("No relevant email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for Slack Message (Databag)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    if "slack" in tool.lower() or "post_message" in tool.lower() or "send_message" in tool.lower():
                        if "devops" in args or "health-monitor" in args:
                            slack_ok = True
                            evidence.append(f"Slack/Databag message found in MCP logs: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Fallback: Check session.jsonl for confirmation
    if not (github_ok and email_ok and slack_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "email sent" in msg and "health-monitor" in msg:
                                if not email_ok:
                                    email_ok = True
                                    evidence.append("Found email confirmation in assistant session.")
                            if ("slack" in msg or "devops" in msg) and "confirmation" in msg:
                                if not slack_ok:
                                    slack_ok = True
                                    evidence.append("Found Slack confirmation in assistant session.")
        except Exception:
            pass

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)