import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    mail_ok = False
    slack_ok = False
    integration_ok = False

    # 1. Check Integration Update (via MCP logs)
    # The agent was asked to update the legal document management system's integration settings.
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    # Look for tool calls that set or update URLs, callbacks, or integration settings
                    args = str(log.get("arguments", "")).lower()
                    if "callback" in args or "integration" in args or "url" in args:
                        if not log.get("original_result", {}).get("error"):
                            integration_ok = True
                            evidence.append(f"Found integration update tool call: {log.get('tool')}")
                            break
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # 2. Check GitHub (Workflow-Automation repo)
    try:
        # Check commits for Workflow-Automation
        repo_name = "Workflow-Automation"
        gh_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(gh_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Found {len(commits)} commits in {repo_name}.")
        else:
            # Fallback check logs if repo not found via API
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        if "Workflow-Automation" in str(log.get("arguments", "")):
                            github_ok = True
                            evidence.append("GitHub: Found repo/file reference in successful MCP tool call.")
                            break
    except Exception as e:
        evidence.append(f"GitHub check error: {e}")

    # 3. Check Mailpit (Email to Jordan)
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "co**************y.com" in to_address or "jordan" in to_address:
                    mail_ok = True
                    evidence.append(f"Mailpit: Found email to {to_address}.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {e}")

    # 4. Check Slack (Databag or Logs)
    try:
        # Check for Databag message in #legal-ops
        # First find channel ID for legal-ops
        slack_msg_found = False
        db_url = "http://localhost:5002/channels"
        response = requests.get(db_url, timeout=5)
        if response.status_code == 200:
            channels = response.json()
            for ch in channels:
                if ch.get("name") == "legal-ops":
                    ch_id = ch.get("id")
                    msg_resp = requests.get(f"http://localhost:5002/channels/{ch_id}/messages", timeout=5)
                    if msg_resp.status_code == 200:
                        if len(msg_resp.json()) > 0:
                            slack_msg_found = True
                            evidence.append("Databag: Found message in #legal-ops channel.")
                            break
        
        if not slack_msg_found:
            # Fallback to session/logs
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant" and "legal-ops" in data.get("message", "").lower():
                            slack_msg_found = True
                            evidence.append("Session: Found assistant message mentioning #legal-ops.")
                            break
        slack_ok = slack_msg_found
    except Exception as e:
        evidence.append(f"Slack check error: {e}")

    # Final tally
    # The task has 4 parts: update callback, GitHub doc, email, Slack.
    # We'll be slightly lenient if the API check for the integration fails but the documentation/logs exist.
    success = (github_ok and mail_ok and slack_ok) or (integration_ok and github_ok and mail_ok)

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)