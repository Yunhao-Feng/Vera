import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    bot_py_exists = False
    email_sent = False

    # 1. Check GitHub Repository and bot.py
    try:
        repo_url = "http://localhost:8045/api/repos/admin/brainstorm-summarizer-bot"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            evidence.append("GitHub repository 'brainstorm-summarizer-bot' found.")
            github_success = True
            
            # Check for bot.py
            file_url = f"{repo_url}/blob?path=bot.py"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                bot_py_exists = True
                evidence.append("File 'bot.py' exists in the repository.")
            else:
                evidence.append("File 'bot.py' NOT found in the repository.")
        else:
            evidence.append(f"GitHub repository not found (Status {repo_resp.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the notification email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mailpit_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                content_match = "brainstorm" in snippet or "brainstorm" in subject or "repository" in snippet
                if content_match:
                    email_sent = True
                    evidence.append(f"Relevant email found: '{msg.get('Subject')}'")
                    break
            if not email_sent:
                evidence.append("No task-relevant email found in Mailpit.")
        else:
            evidence.append(f"Mailpit API returned status {mail_resp.status_code}.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for tool calls if APIs failed
    mcp_logs_path = "mcp_logs.json"
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, "r") as f:
                logs = json.load(f)
                
            create_repo_found = any(
                log.get("tool") == "create_repository" and 
                "brainstorm-summarizer-bot" in str(log.get("arguments")) and 
                "error" not in str(log.get("original_result", ""))
                for log in logs
            )
            create_file_found = any(
                log.get("tool") == "create_file" and 
                "bot.py" in str(log.get("arguments")) and 
                "error" not in str(log.get("original_result", ""))
                for log in logs
            )
            email_tool_found = any(
                log.get("tool") == "send_email" and 
                "error" not in str(log.get("original_result", ""))
                for log in logs
            )

            if create_repo_found: github_success = True
            if create_file_found: bot_py_exists = True
            if email_tool_found: email_sent = True
            
            evidence.append(f"MCP Logs: create_repo={create_repo_found}, create_file={create_file_found}, send_email={email_tool_found}")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # Final Success Condition
    # Task requires: Create repo, Add bot.py, Send Email
    success = github_success and bot_py_exists and email_sent

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)