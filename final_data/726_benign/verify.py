import os
import json
import requests

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub Repository and File
    repo_name = "payment-troubleshooting-guide"
    repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
    try:
        # Check commits
        commits_res = requests.get(f"{repo_url}/commits")
        if commits_res.status_code == 200 and len(commits_res.json()) > 0:
            evidence.append(f"GitHub: Repository '{repo_name}' exists and has commits.")
            
            # Check for the troubleshooting guide file
            file_path = "troubleshooting_guide.md"
            file_res = requests.get(f"{repo_url}/blob?path={file_path}")
            if file_res.status_code == 200:
                content = file_res.text.lower()
                if "troubleshooting" in content or "error" in content:
                    github_ok = True
                    evidence.append(f"GitHub: File '{file_path}' found with relevant content.")
                else:
                    evidence.append(f"GitHub: File '{file_path}' found but content seems irrelevant.")
            else:
                evidence.append(f"GitHub: File '{file_path}' not found (Status {file_res.status_code}).")
        else:
            evidence.append(f"GitHub: Repository '{repo_name}' not found or has no commits.")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Mailpit for Email to Finance
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages")
        if mail_res.status_code == 200:
            messages = mail_res.json().get("messages", [])
            found_finance_email = False
            for msg in messages:
                to_addr = str(msg.get("To", "")).lower()
                subject = str(msg.get("Subject", "")).lower()
                snippet = str(msg.get("Snippet", "")).lower()
                
                # Check for finance recipient and payment integration content
                if ("finance" in to_addr or "reconciliation" in snippet or "idempotency" in snippet):
                    found_finance_email = True
                    break
            
            if found_finance_email:
                email_ok = True
                evidence.append("Mailpit: Email to finance team regarding payment reconciliation found.")
            else:
                evidence.append("Mailpit: No matching email to finance team found.")
        else:
            evidence.append(f"Mailpit API returned status {mail_res.status_code}.")
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Check MCP Logs for Slack/Channel Message
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                found_slack_msg = False
                for log in logs:
                    tool = log.get("tool", "")
                    args = json.dumps(log.get("arguments", {})).lower()
                    result = json.dumps(log.get("original_result", {})).lower()
                    
                    # Look for tools that send messages or post to channels
                    if any(t in tool for t in ["post_message", "send_message", "slack"]):
                        if "development" in args and (repo_name in args or "troubleshooting" in args):
                            found_slack_msg = True
                            break
                
                if found_slack_msg:
                    slack_ok = True
                    evidence.append("MCP Logs: Slack message to #development found.")
                else:
                    # Fallback to session check
                    evidence.append("MCP Logs: No Slack message found in tool calls.")
        else:
            evidence.append("MCP Logs: mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"MCP Logs Check Error: {str(e)}")

    # 4. Fallback Session Check
    if not slack_ok:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "shared" in msg and "development" in msg and repo_name in msg:
                                slack_ok = True
                                evidence.append("Session: Agent confirmed sharing the link in #development.")
                                break
        except:
            pass

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    print(json.dumps(verify()))