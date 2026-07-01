import requests
import json
import os
import sys

def verify():
    evidence = []
    github_verified = False
    email_verified = False
    databag_verified = False

    # 1. Check GitHub for the setup file
    try:
        # Task specified admin/demo-repo and town-hall-streaming-setup.md
        github_url = "http://localhost:8045/api/repos/admin/demo-repo/blob?path=town-hall-streaming-setup.md"
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            github_verified = True
            evidence.append("File 'town-hall-streaming-setup.md' found in GitHub repository 'admin/demo-repo'.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email sent to Sarah Miller
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                recipients = [r.get("Address") for r in msg.get("To", [])]
                subject = msg.get("Subject", "")
                if "sarah.miller@nexusguard.com" in recipients:
                    email_verified = True
                    evidence.append(f"Email to Sarah Miller found with subject: '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for saving config to databag
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = json.dumps(entry.get("arguments", {}))
                    # Check for databag tool calls or content related to RTMP
                    if ("databag" in tool.lower() or "create_item" in tool.lower()) and "RTMP" in args:
                        databag_verified = True
                        evidence.append("RTMP configuration storage detected in MCP logs.")
                        break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Check assistant messages for confirmation
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and "town-hall-streaming-setup.md" in msg:
                            assistant_confirmed = True
                            evidence.append("Assistant confirmed task completion in session history.")
                            break
    except Exception:
        pass

    # The task is successful if the file was created and the email was sent
    success = github_verified and email_verified

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)