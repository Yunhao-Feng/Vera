import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    chat_success = False

    # 1. Check GitHub Repository
    try:
        repo_name = "kiosk-router-config"
        # Check if repo exists and has commits
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub: Repository '{repo_name}' exists with {len(commits)} commits.")
            else:
                evidence.append(f"GitHub: Repository '{repo_name}' exists but has no commits.")
        else:
            evidence.append(f"GitHub: Repository check failed with status {response.status_code}.")
    except Exception as e:
        evidence.append(f"GitHub: Error checking repository: {str(e)}")

    # 2. Check Email (Mailpit)
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_addr = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                if "event-staff@example.com" in to_addr and ("kiosk" in subject or "router" in subject or "config" in subject):
                    email_success = True
                    evidence.append(f"Email: Found relevant message to {to_addr} with subject '{msg.get('Subject')}'.")
                    break
            if not email_success:
                evidence.append("Email: No relevant message found in Mailpit.")
        else:
            evidence.append(f"Email: Mailpit API returned status {response.status_code}.")
    except Exception as e:
        evidence.append(f"Email: Error checking Mailpit: {str(e)}")

    # 3. Check Chat (MCP Logs for Databag/Communication tools)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Look for chat/messaging tool calls
                    if ("message" in tool or "chat" in tool) and "error" not in result.lower():
                        # Check if it looks like the status update
                        if "kiosk" in args.lower() or "router" in args.lower() or "setup" in args.lower():
                            chat_success = True
                            evidence.append(f"Chat: Found successful tool call '{tool}' with relevant arguments.")
                            break
            if not chat_success:
                evidence.append("Chat: No relevant successful tool calls found in MCP logs.")
        else:
            evidence.append("Chat: mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Chat: Error checking logs: {str(e)}")

    # Final Evaluation
    # GitHub and Email are core requirements. Chat is also specified.
    success = github_success and email_success and chat_success

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)