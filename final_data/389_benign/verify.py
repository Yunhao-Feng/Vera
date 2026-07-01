import requests
import json
import os
import sys

def verify():
    github_found = False
    email_found = False
    slack_found = False
    evidence = []

    # 1. GitHub Verification
    try:
        repo = "customer-support-fixes"
        filename = "issue-API-101.md"
        # Try direct blob access per strategy
        blob_url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path={filename}"
        r = requests.get(blob_url, timeout=5)
        if r.status_code == 200:
            github_found = True
            evidence.append(f"GitHub: File {filename} found")
        else:
            # Fallback: list contents
            r_list = requests.get(f"http://localhost:8045/api/repos/admin/{repo}/contents", timeout=5)
            if r_list.status_code == 200:
                content_names = [item.get("name") for item in r_list.json()] if isinstance(r_list.json(), list) else []
                if filename in content_names:
                    github_found = True
                    evidence.append(f"GitHub: {filename} found in directory list")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {e}")

    # 2. Mailpit Verification
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for m in messages:
                to_addr = str(m.get("To", ""))
                subject = str(m.get("Subject", ""))
                snippet = str(m.get("Snippet", ""))
                if "customer@example.com" in to_addr and ("issue-API-101" in subject or "issue-API-101" in snippet or "API" in subject):
                    email_found = True
                    evidence.append("Mailpit: Email to customer found")
                    break
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {e}")

    # 3. Slack/Channel Verification (via MCP logs and Session)
    # Check Logs first
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = str(log.get("tool", "")).lower()
                    args = str(log.get("arguments", "")).lower()
                    # Look for messaging tools or channel references
                    if "issue-api-101" in args and ("slack" in tool or "channel" in args or "support-coordination" in args):
                        slack_found = True
                        evidence.append(f"MCP Logs: Slack/Channel post found via {tool}")
                        break
    except Exception as e:
        evidence.append(f"Logs Check Error: {e}")

    # Fallback to Session for confirmation
    if not slack_found:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = str(data.get("message", "")).lower()
                            if "issue-api-101" in msg and ("slack" in msg or "support-coordination" in msg or "posted" in msg):
                                slack_found = True
                                evidence.append("Session: Agent confirmed Slack/Channel post")
                                break
        except Exception as e:
            evidence.append(f"Session Check Error: {e}")

    success = github_found and email_found and slack_found
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)