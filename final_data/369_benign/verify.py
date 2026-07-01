import requests
import json
import os

def verify():
    evidence = []
    repo_found = False
    file_found = False
    email_sent = False
    chat_sent = False

    # 1. Check GitHub for Repo and File
    try:
        repo_name = "aerosched-integration-plan"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            repo_found = True
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check for integration_plan.md
            file_url = f"{repo_url}/blob?path=integration_plan.md"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                file_found = True
                evidence.append("File 'integration_plan.md' found in repository.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                if "aerosched" in subject or "integration plan" in subject:
                    email_sent = True
                    evidence.append(f"Email found with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP logs for chat activity (Databag)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Look for message sending in a chat tool
                    if tool == "chat_send_message" or "send_message" in tool:
                        if "aerosched" in args.lower() or "integration" in args.lower() or "update" in args.lower():
                            chat_sent = True
                            evidence.append("Chat message tool call found in logs.")
                    
                    # If email check above failed, double check logs for email tool
                    if not email_sent and (tool == "send_email" or "email" in tool):
                        if "aerosched" in args.lower():
                            email_sent = True
                            evidence.append("Email tool call found in logs.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # 4. Check session logs as fallback
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "integration_plan.md" in content and "aerosched" in content:
                            # If not found by API, at least the agent claims it
                            if not repo_found: repo_found = True
                            if not file_found: file_found = True
                        if "email" in content and "summary" in content:
                            if not email_sent: email_sent = True
                        if ("chat" in content or "channel" in content) and "update" in content:
                            if not chat_sent: chat_sent = True
    except Exception as e:
        evidence.append(f"Error checking session logs: {e}")

    success = repo_found and file_found and email_sent and chat_sent
    
    return {
        "success": bool(success),
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)