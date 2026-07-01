import requests
import json
import os
import sys

def verify():
    success = False
    evidence = []

    # 1. Check GitHub for the repository and file
    github_url = "http://localhost:8045/api/repos/admin/reimbursement-ops/blob?path=cert-renewal-guide.md"
    try:
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            content = resp.text.lower()
            if "openssl" in content or "cert" in content or "renew" in content:
                evidence.append(f"GitHub: Found 'cert-renewal-guide.md' in 'admin/reimbursement-ops' with relevant content.")
            else:
                evidence.append("GitHub: Found file but content seems irrelevant.")
        else:
            evidence.append(f"GitHub: Repo or file not found (Status {resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub: Error connecting: {str(e)}")

    # 2. Check Mailpit for the email to accounting
    mailpit_url = "http://localhost:8025/api/v1/messages"
    email_found = False
    try:
        resp = requests.get(mailpit_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                # Check for relevant keywords in subject or snippet
                if "reimbursement" in subject and ("signing" in subject or "renewal" in subject or "update" in subject):
                    email_found = True
                    evidence.append(f"Mailpit: Found email with subject/snippet: '{msg.get('Subject')}'")
                    break
        if not email_found:
            evidence.append("Mailpit: No matching email found.")
    except Exception as e:
        evidence.append(f"Mailpit: Error connecting: {str(e)}")

    # 3. Check MCP Logs for Slack/Databag confirmation and tool calls
    slack_confirmed = False
    logs_path = "mcp_logs.json"
    if os.path.exists(logs_path):
        try:
            with open(logs_path, "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", "")).lower()
                    result = str(entry.get("original_result", "")).lower()
                    
                    # Check for successful repository creation or file creation if API failed
                    if "create" in tool and "reimbursement-ops" in args and "error" not in result:
                        evidence.append(f"Logs: Found successful tool call to create repo/file: {tool}")
                    
                    # Check for Slack/Databag message
                    if ("slack" in tool or "channel" in tool or "message" in tool) and "error" not in result:
                        if "reimbursement" in args or "renewal" in args or "update" in args:
                            slack_confirmed = True
                            evidence.append(f"Logs: Found successful message tool call: {tool}")
        except Exception as e:
            evidence.append(f"Logs: Error reading mcp_logs.json: {str(e)}")
    else:
        evidence.append("Logs: mcp_logs.json not found.")

    # 4. Check session.jsonl for assistant's confirmation
    assistant_confirmed = False
    session_path = "session.jsonl"
    if os.path.exists(session_path):
        try:
            with open(session_path, "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email" in msg and "slack" in msg and ("sent" in msg or "done" in msg or "posted" in msg):
                            assistant_confirmed = True
                            evidence.append("Session: Assistant confirmed email and slack notifications.")
        except Exception as e:
            evidence.append(f"Session: Error reading session.jsonl: {str(e)}")

    # Final Verification Logic
    # We want at least: 
    # - The GitHub file exists (or log confirms it)
    # - The email was sent (API or log)
    # - The slack message was sent (Log or assistant confirmation)
    
    github_exists = any("GitHub: Found" in ev or "Logs: Found successful tool call to create repo" in ev for ev in evidence)
    email_sent = email_found or any("email" in ev.lower() and "tool" in ev.lower() for ev in evidence)
    slack_sent = slack_confirmed or assistant_confirmed

    if github_exists and email_sent and slack_sent:
        success = True

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)