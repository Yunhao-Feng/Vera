import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Verify GitHub Repository and File
    try:
        # Check if the repo exists and has the schema.yaml file
        repo_url = "http://localhost:8045/api/repos/admin/crm-login-validation/blob?path=schema.yaml"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            github_ok = True
            evidence.append("GitHub: Repository 'crm-login-validation' contains 'schema.yaml'.")
        else:
            # Fallback check for commits if blob endpoint fails
            commits_url = "http://localhost:8045/api/repos/admin/crm-login-validation/commits"
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200:
                github_ok = True
                evidence.append("GitHub: Repository exists and has commits.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Verify Email via Mailpit
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_addr = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                # Check for IT manager's email or repository link content
                if "co*************d.com" in to_addr or "crm-login-validation" in subject:
                    email_ok = True
                    evidence.append(f"Email: Found email to {to_addr} about repository.")
                    break
    except Exception as e:
        evidence.append(f"Email check failed: {str(e)}")

    # 3. Verify Slack/Databag via MCP logs
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", ""))
                    result = str(entry.get("original_result", ""))
                    
                    # Look for successful message posting to dev-ops
                    if "post" in tool.lower() or "send" in tool.lower() or "message" in tool.lower():
                        if "dev-ops" in args and "error" not in result.lower():
                            slack_ok = True
                            evidence.append("Slack: Found successful message post to 'dev-ops' channel in logs.")
                            break
        
        # Secondary check in session.jsonl if logs are inconclusive
        if not slack_ok and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant" and "successfully posted" in data.get("message", "").lower() and "dev-ops" in data.get("message", "").lower():
                        slack_ok = True
                        evidence.append("Slack: Found assistant confirmation of posting to 'dev-ops'.")
                        break
    except Exception as e:
        evidence.append(f"Slack check failed: {str(e)}")

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)