import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    notification_ok = False

    # 1. Check GitHub for the architecture-docs file
    try:
        repo = "architecture-docs"
        path = "partition-strategy.md"
        url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path={path}"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            content = response.text.lower()
            if "activation" in content and "partition" in content:
                github_ok = True
                evidence.append(f"Found file {path} in repo {repo} with relevant content.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email to systems lead
    try:
        url = "http://localhost:8025/api/v1/messages"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                to_addr = str(msg.get("To", "")).lower()
                # Sarah Miller or Systems Lead
                if "partition" in subject or "strategy" in subject:
                    email_ok = True
                    evidence.append(f"Found email with subject: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for the notification in #dev-ops
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = json.dumps(entry.get("arguments", {})).lower()
                    # Look for messaging tools (databag, slack, etc.)
                    if ("message" in tool or "post" in tool or "send" in tool) and "dev-ops" in args:
                        notification_ok = True
                        evidence.append(f"Found notification tool call in logs: {tool}")
                        break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation if other checks are thin
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "partition-strategy.md" in msg and ("email" in msg or "notified" in msg):
                            # This serves as secondary evidence
                            evidence.append("Found assistant confirmation in session logs.")
    except Exception as e:
        pass

    # Success criteria: 
    # Must have the documentation file (github_ok) 
    # AND at least one form of communication (email or notification).
    success = github_ok and (email_ok or notification_ok)
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)