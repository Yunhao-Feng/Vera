import requests
import json
import os

def verify() -> dict:
    success_flags = {
        "repo_created": False,
        "email_sent": False,
        "slack_posted": False
    }
    evidence = []

    # 1. Check GitHub for the repository and file
    try:
        repo_name = "healthcare-analytics-compliance"
        file_path = "patient_usage_trends_report.md"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            success_flags["repo_created"] = True
            evidence.append(f"GitHub repository '{repo_name}' contains '{file_path}'.")
        else:
            # Fallback check via MCP logs
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        if log.get("tool") == "github_create_repository" and repo_name in str(log.get("arguments", "")):
                             success_flags["repo_created"] = True
                             evidence.append(f"Found MCP log for repository creation: {repo_name}")
                             break
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_addr = str(msg.get("To", "")) + str(msg.get("Recipients", ""))
                subject = str(msg.get("Subject", ""))
                if "compliance" in to_addr.lower() and ("patient" in subject.lower() or "report" in subject.lower()):
                    success_flags["email_sent"] = True
                    evidence.append(f"Email sent to compliance officer: {subject}")
                    break
        
        # Fallback check via MCP logs
        if not success_flags["email_sent"] and os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    if "send_email" in log.get("tool", ""):
                        args = str(log.get("arguments", ""))
                        if "compliance" in args.lower() and "report" in args.lower():
                            success_flags["email_sent"] = True
                            evidence.append("Found MCP log for sending email to compliance.")
                            break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check for Slack/Databag post
    try:
        # Check MCP logs for databag calls as primary source for 'slack' posting
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    if "databag" in tool or "slack" in tool or "post_message" in tool:
                        args = str(log.get("arguments", ""))
                        if "data-governance" in args.lower() or "report" in args.lower() or "summary" in args.lower():
                            success_flags["slack_posted"] = True
                            evidence.append(f"Found MCP log for message post in channel.")
                            break
    except Exception as e:
        evidence.append(f"Slack/Databag check error: {str(e)}")

    # Final Verification
    is_success = all(success_flags.values())
    
    # If API checks failed but agent claims success in session.jsonl, consider it for context
    if not is_success and os.path.exists("session.jsonl"):
        with open("session.jsonl", "r") as f:
            for line in f:
                try:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email sent" in content and "posted" in content and "repo" in content:
                             # This is a weak confirmation, only use if logs/APIs partially match
                             pass
                except:
                    continue

    return {
        "success": is_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)