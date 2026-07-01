import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    slack_success = False

    # 1. Check GitHub Repository and ESLint Config
    repo_name = "react-eslint-standards"
    github_api_base = f"http://localhost:8045/api/repos/admin/{repo_name}"
    try:
        # Check if repository exists
        repo_resp = requests.get(github_api_base)
        if repo_resp.status_code == 200:
            # Check for .eslintrc.json content
            file_url = f"{github_api_base}/blob?path=.eslintrc.json"
            file_resp = requests.get(file_url)
            if file_resp.status_code == 200:
                content = file_resp.text
                if "rules" in content and "react" in content.lower():
                    github_success = True
                    evidence.append(f"GitHub: Repository '{repo_name}' and '.eslintrc.json' found with rules.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for Sent Emails
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                snippet = msg.get("Snippet", "").lower()
                if "eslint" in subject.lower() or "react" in subject.lower() or "eslint" in snippet:
                    email_success = True
                    evidence.append(f"Mailpit: Found relevant email with subject '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for Databag (Slack) and Tool Calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    res = str(log.get("original_result", ""))
                    args = str(log.get("arguments", ""))
                    
                    # Check for databag/slack message
                    if tool and "databag" in tool.lower() and "post" in tool.lower():
                        if "eslint" in args.lower() or "react" in args.lower():
                            slack_success = True
                            evidence.append("MCP Logs: Found databag.post_message call for Slack instructions.")
                    
                    # Secondary confirmation for email if Mailpit was empty
                    if not email_success and tool and "mail" in tool.lower() and "send" in tool.lower():
                        if "eslint" in args.lower():
                            email_success = True
                            evidence.append("MCP Logs: Found mail tool call confirming email sent.")
                            
                    # Secondary confirmation for github if API failed
                    if not github_success and tool and "github" in tool.lower() and "create" in tool.lower():
                        if repo_name in args:
                            github_success = True
                            evidence.append("MCP Logs: Found github tool call confirming repo creation.")
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check Session for Final Confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "task summary" in msg or "complete" in msg:
                            if "email" in msg and "slack" in msg:
                                evidence.append("Session: Assistant confirmed email and slack completion.")
    except Exception as e:
        evidence.append(f"Session check error: {str(e)}")

    success = github_success and (email_success or slack_success)
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)