import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub Repository and File
    try:
        repo_url = "http://localhost:8045/api/repos/admin/regional-fleet-integration/commits"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            file_url = "http://localhost:8045/api/repos/admin/regional-fleet-integration/blob?path=integration_requirements.md"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200 and ("Embraer" in file_resp.text or "fleet" in file_resp.text):
                github_ok = True
                evidence.append("GitHub repository and integration_requirements.md found.")
            else:
                evidence.append("GitHub repo found, but integration_requirements.md is missing or empty.")
        else:
            evidence.append("GitHub repository 'regional-fleet-integration' not found.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email to logistics
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for logistics and fleet keywords
                if any(k in snippet or k in subject for k in ["logistics", "fleet", "integration", "embraer"]):
                    email_ok = True
                    evidence.append(f"Email found in Mailpit: {msg.get('Subject')}")
                    break
            if not email_ok:
                evidence.append("No relevant email found in Mailpit.")
        else:
            evidence.append("Could not connect to Mailpit API.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for Slack/Databag update
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", "")).lower()
                    result = str(entry.get("original_result", "")).lower()
                    
                    # Look for messaging tools (slack, databag, etc.)
                    if any(t in tool for t in ["message", "post", "send", "slack", "databag"]):
                        if "maintenance" in args or "fleet" in args or "integration" in args:
                            if "error" not in result:
                                slack_ok = True
                                evidence.append(f"Slack/Databag update found in MCP logs: {tool}")
                                break
            if not slack_ok:
                evidence.append("No successful Slack/Databag update found in MCP logs.")
        else:
            evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # 4. Check Assistant Response for confirmation if Slack check failed in logs
    if not slack_ok:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "slack" in msg and "maintenance" in msg:
                                slack_ok = True
                                evidence.append("Assistant confirmed Slack update in session logs.")
                                break
        except Exception as e:
            evidence.append(f"Error checking session.jsonl: {str(e)}")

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