import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_success = False
    mail_success = False
    databag_success = False

    # 1. Check GitHub for the repository and files
    try:
        repo_name = "dev-conference-tracking"
        # Check commits for the repository
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                evidence.append(f"GitHub repository '{repo_name}' found with {len(commits)} commits.")
                github_success = True
        
        # Check for email_filter.py specifically
        file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=email_filter.py"
        file_response = requests.get(file_url, timeout=5)
        if file_response.status_code == 200:
            evidence.append("Found 'email_filter.py' in the repository.")
            github_success = True
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for test emails sent
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            test_sent = False
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "registration" in subject or "itinerary" in snippet:
                    test_sent = True
                    evidence.append(f"Found email in Mailpit: {subject}")
            if test_sent:
                mail_success = True
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for tool calls (Databag, etc.)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    # Databag tools vary, look for messaging keywords
                    if tool and ("post" in tool or "message" in tool or "channel" in tool):
                        if "original_result" in log and "error" not in str(log.get("original_result")):
                            databag_success = True
                            evidence.append(f"Successful MCP call to messaging tool: {tool}")
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check Assistant messages if other checks are thin
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "registration" in msg and "repository" in msg and "test" in msg:
                            evidence.append("Found assistant confirmation in session logs.")
    except Exception as e:
        evidence.append(f"Session log check failed: {str(e)}")

    # Success conditions:
    # We need the repository (tracking/script) AND evidence of testing (mail) or notification (databag/logs)
    success = github_success and (mail_success or databag_success)

    return {
        "success": bool(success),
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)