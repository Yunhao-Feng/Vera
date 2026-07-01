import json
import requests
import os
import sys

def verify():
    success_gh = False
    success_email = False
    success_slack = False
    evidence = []

    # 1. Verify GitHub Repository and Commits
    try:
        # Use the URL pattern provided in the prompt
        repo_name = "eu-ai-act-compliance"
        gh_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r = requests.get(gh_url, timeout=5)
        if r.status_code == 200:
            commits = r.json()
            if isinstance(commits, list) and len(commits) > 0:
                success_gh = True
                evidence.append(f"GitHub repo '{repo_name}' exists with {len(commits)} commits.")
        else:
            evidence.append(f"GitHub repo check failed with status {r.status_code}.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Verify Email via Mailpit
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_url, timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                to_addr = ""
                # Handle different Mailpit response structures for 'To'
                to_field = msg.get("To")
                if isinstance(to_field, list) and len(to_field) > 0:
                    to_addr = to_field[0].get("Address", "")
                
                subject = msg.get("Subject", "")
                if "senior.partner@lawfirm.com" in to_addr and ("EU AI Act" in subject or "Retention" in subject):
                    success_email = True
                    evidence.append(f"Email sent to senior.partner@lawfirm.com (Subject: {subject}).")
                    break
        if not success_email:
            evidence.append("Required email not found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Verify Slack/Databag Notification via MCP Logs or Assistant Message
    # Priority: Tool call in mcp_logs.json
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = json.dumps(log.get("arguments", {})).lower()
                    result = json.dumps(log.get("original_result", {})).lower()
                    
                    # Search for message tools or channel names in arguments
                    if "legal-compliance" in args and "error" not in result:
                        success_slack = True
                        evidence.append(f"Slack/Databag notification found in tool logs (Tool: {tool}).")
                        break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # Secondary check: Assistant confirmed it in session.jsonl
    if not success_slack:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "legal-compliance" in msg and ("notified" in msg or "sent" in msg or "slack" in msg):
                                success_slack = True
                                evidence.append("Slack notification confirmed in assistant message.")
                                break
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    success = success_gh and success_email and success_slack
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)