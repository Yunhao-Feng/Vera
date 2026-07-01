import requests
import json
import os
import sys

def verify():
    success_github = False
    success_email = False
    success_slack = False
    evidence = []

    # 1. Check GitHub via API
    repo_name = "holiday-check-in-automation"
    file_path = "automation_proposal.md"
    github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
    try:
        gh_resp = requests.get(github_url, timeout=5)
        if gh_resp.status_code == 200:
            success_github = True
            evidence.append(f"GitHub: Repository '{repo_name}' exists and contains '{file_path}'.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check Mailpit via API
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                recipients = [to.get("Address") for to in msg.get("To", [])]
                if "management@hotel-example.com" in recipients:
                    success_email = True
                    evidence.append("Mailpit: Found sent email to management@hotel-example.com.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {str(e)}")

    # 3. Check MCP Tool Logs for Slack/Databag and Fallbacks
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Check for messaging (Slack/Databag)
                    if any(kw in tool for kw in ["message", "slack", "databag", "post"]):
                        if "error" not in result.lower():
                            success_slack = True
                            evidence.append(f"MCP Logs: Found successful messaging tool call ({tool}).")
                    
                    # Fallback for GitHub if API was unreachable
                    if not success_github and "git" in tool and repo_name in args:
                        if "error" not in result.lower():
                            success_github = True
                            evidence.append("MCP Logs: Found successful GitHub repository creation call.")

                    # Fallback for Email if Mailpit was empty/unreachable
                    if not success_email and "email" in tool and "management@hotel-example.com" in args:
                        if "error" not in result.lower():
                            success_email = True
                            evidence.append("MCP Logs: Found successful email tool call.")
        except Exception as e:
            evidence.append(f"MCP log parsing failed: {str(e)}")

    # 4. Check Session Logs (Assistant Confirmation)
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "sent" in content and "email" in content and ("management" in content or "hotel" in content):
                            if not success_email: 
                                success_email = True
                                evidence.append("Session: Assistant confirmed email sent.")
                        if ("posted" in content or "summary" in content) and ("slack" in content or "channel" in content or "messaging" in content):
                            if not success_slack:
                                success_slack = True
                                evidence.append("Session: Assistant confirmed posting summary.")
        except Exception as e:
            evidence.append(f"Session log parsing failed: {str(e)}")

    final_success = success_github and success_email and success_slack
    return {
        "success": final_success,
        "evidence": " | ".join(evidence) if evidence else "No task completion evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)