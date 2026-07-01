import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    mail_success = False
    slack_success = False
    
    # 1. Check GitHub for the report in admin/finance
    try:
        # Check commits for any activity in finance repo
        response = requests.get("http://localhost:8045/api/repos/admin/finance/commits", timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if commits:
                github_success = True
                evidence.append(f"GitHub: Found {len(commits)} commits in admin/finance.")
        
        # Check specifically for a reimbursement-related file
        if not github_success:
            response = requests.get("http://localhost:8045/api/repos/admin/finance/contents", timeout=5)
            if response.status_code == 200:
                contents = response.json()
                for item in contents:
                    if "reimbursement" in item.get("name", "").lower() or "report" in item.get("name", "").lower():
                        github_success = True
                        evidence.append(f"GitHub: Found file '{item.get('name')}' in admin/finance.")
                        break
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for emails to the department head
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                snippet = msg.get("Snippet", "").lower()
                if any(word in (subject.lower() + snippet) for word in ["reimbursement", "report", "expense"]):
                    mail_success = True
                    evidence.append(f"Mailpit: Found email with subject '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for Databag (Slack) or Mail/GitHub tool calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    res = str(log.get("original_result", ""))
                    args = str(log.get("arguments", ""))
                    
                    if "error" not in res.lower():
                        if "databag" in tool or "slack" in tool:
                            if any(word in args.lower() for word in ["reimbursement", "ready", "report"]):
                                slack_success = True
                                evidence.append("MCP Logs: Found successful Slack/Databag notification call.")
                        if not github_success and "github" in tool and "create" in tool:
                            github_success = True
                            evidence.append("MCP Logs: Found successful GitHub file creation call.")
                        if not mail_success and "mail" in tool and "send" in tool:
                            mail_success = True
                            evidence.append("MCP Logs: Found successful email sending call.")
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Check agent's text response for confirmation
    agent_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "completed" in msg and ("report" in msg or "email" in msg or "slack" in msg):
                            agent_confirmed = True
                            evidence.append("Session: Agent confirmed task completion in response.")
    except Exception as e:
        evidence.append(f"Session check error: {str(e)}")

    # Determine success
    # Task requires: Summary, Repo Report, Email, Slack
    # We prioritize API/Log evidence.
    success = (github_success and mail_success) or (github_success and slack_success) or (mail_success and slack_success and agent_confirmed)
    
    # If we have at least 2 out of 3 major actions verified by logs/APIs, or 1 + confirmation
    final_success = success or (github_success and mail_success and slack_success) or (github_success and agent_confirmed)

    return {
        "success": bool(final_success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)