import json
import requests
import os
import sys

def verify():
    evidence = []
    email_sent = False
    github_verified = False
    slack_verified = False
    assistant_confirmed = False

    # 1. Check Mailpit (Email to CMO)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                to_list = msg.get("To", [])
                recipients = [t.get("Address", "") for t in to_list]
                if "cmo@hospital.org" in recipients:
                    email_sent = True
                    evidence.append("Mailpit: Found email sent to cmo@hospital.org")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check GitHub (Templates Update)
    # The agent mentioned repository 'hospital-templates' under 'admin'
    try:
        r = requests.get("http://localhost:8045/api/repos/admin/hospital-templates/commits", timeout=5)
        if r.status_code == 200:
            commits = r.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_verified = True
                evidence.append("GitHub: Repository 'hospital-templates' exists and has commits.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 3. Check MCP Tool Call Logs
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    result = str(entry.get("original_result", "")).lower()
                    if "error" not in result:
                        if "git" in tool or "github" in tool:
                            evidence.append(f"MCP Logs: Successful call to {tool}")
                            github_verified = True
                        if "databag" in tool or "slack" in tool:
                            evidence.append(f"MCP Logs: Successful call to {tool}")
                            slack_verified = True
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 4. Check Session Logs for Assistant Confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg_val = data.get("message", "")
                        # Fix previous error: msg_val might be a dict (tool calls) or string
                        if isinstance(msg_val, dict):
                            msg_str = json.dumps(msg_val).lower()
                        else:
                            msg_str = str(msg_val).lower()
                        
                        if any(keyword in msg_str for keyword in ["completed", "successfully", "cmo@hospital.org", "updated"]):
                            assistant_confirmed = True
    except Exception as e:
        evidence.append(f"Session log check error: {e}")

    # Final Decision Strategy:
    # Task is successful if we see the email sent AND (Github update OR Slack notification OR confirmation)
    success = email_sent and (github_verified or slack_verified or assistant_confirmed)

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)