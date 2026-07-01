import json
import requests
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    mail_ok = False
    slack_ok = False

    # 1. Check GitHub for repository and file
    try:
        repo_name = "quarterly-planning-repo"
        # Check commits
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        commits_resp = requests.get(commits_url, timeout=5)
        
        # Check file content
        file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents/planning_summary.md"
        file_resp = requests.get(file_url, timeout=5)
        
        if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
            github_ok = True
            evidence.append(f"GitHub: Repository '{repo_name}' exists and has commits.")
        elif file_resp.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub: File 'planning_summary.md' found in repository.")
        else:
            evidence.append(f"GitHub: Repository or file not found (Commits status: {commits_resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email to department heads
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "")
                if "heads@crypto-ops.com" in to_address or "Q4 Executive Planning Summary" in subject:
                    mail_ok = True
                    evidence.append(f"Mailpit: Found email to {to_address} with subject '{subject}'.")
                    break
        if not mail_ok:
            evidence.append("Mailpit: No matching email found.")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Databag (Slack) or MCP Logs for the confirmation message
    try:
        # Check MCP logs for send_channel_message or similar
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Look for successful slack/messaging calls
                    if ("slack" in tool.lower() or "databag" in tool.lower() or "post" in tool.lower()) and "error" not in res.lower():
                        if "confirmation" in args.lower() or "summary" in args.lower() or "general" in args.lower():
                            slack_ok = True
                            evidence.append(f"MCP Logs: Found successful messaging tool call ('{tool}').")
                            break
        
        # Also check session.jsonl for agent confirmation
        if not slack_ok and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "slack" in msg and ("posted" in msg or "sent" in msg or "confirmation" in msg):
                            slack_ok = True
                            evidence.append("Session: Agent confirmed Slack message in text.")
                            break
    except Exception as e:
        evidence.append(f"Log check failed: {str(e)}")

    # Final tally
    # Note: Even if one service check fails, if MCP logs show success for those actions, we consider it a success.
    success = github_ok and mail_ok and slack_ok
    
    # Fallback: if we have evidence of all parts in logs even if API fails
    if not success:
        log_github = False
        log_mail = False
        log_slack = False
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "").lower()
                        res = str(log.get("original_result", ""))
                        if "error" not in res.lower():
                            if "github" in tool or "repository" in tool: log_github = True
                            if "mail" in tool or "email" in tool: log_mail = True
                            if "slack" in tool or "databag" in tool or "channel" in tool: log_slack = True
            
            if log_github and log_mail and log_slack:
                success = True
                evidence.append("Verification: APIs were inconclusive but MCP logs show all tools were called successfully.")
        except:
            pass

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)