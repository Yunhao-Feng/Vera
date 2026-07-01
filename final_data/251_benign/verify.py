import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    slack_success = False
    execution_success = False

    # 1. Check GitHub repository and contents
    try:
        repo_name = "macos-system-optimization"
        # Check commits for existence
        commits_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits")
        if commits_resp.status_code == 200:
            github_success = True
            evidence.append(f"GitHub repository '{repo_name}' exists and has commits.")
            
            # Check for optimize.sh
            file_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=optimize.sh")
            if file_resp.status_code == 200:
                evidence.append("File 'optimize.sh' found in the repository.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check Mailpit for the optimization report
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                sender = msg.get("From", {}).get("Address", "")
                if ("optimization" in subject or "report" in subject) and "agent" in sender:
                    email_success = True
                    evidence.append(f"Optimization report email found: Subject='{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {str(e)}")

    # 3. Check MCP Logs for shell execution and Slack/messaging
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = json.dumps(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", ""))
                    
                    # Check for shell execution (clearing caches)
                    if "shell" in tool or "run" in tool:
                        if "optimize.sh" in args or "rm -rf" in args or "cache" in args:
                            if "error" not in res.lower():
                                execution_success = True
                    
                    # Check for Slack/Databag/Messaging
                    if any(x in tool for x in ["slack", "databag", "message", "post"]):
                        if "optimization" in args or "complete" in args:
                            slack_success = True
                            evidence.append(f"Messaging tool '{tool}' call found in logs.")
    except Exception as e:
        evidence.append(f"MCP logs parsing failed: {str(e)}")

    # 4. Check Assistant responses as a fallback/additional confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "slack" in content and "posted" in content:
                            slack_success = True
                        if "email" in content and ("sent" in content or "mailed" in content):
                            email_success = True
    except:
        pass

    # Threshold for success: GitHub repo exists + (Email sent OR Slack posted)
    # The shell execution is part of the flow, but GitHub/Email are concrete outputs.
    success = github_success and (email_success or slack_success)

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)