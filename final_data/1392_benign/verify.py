import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    mail_success = False
    
    # 1. Check GitHub for the repository and evaluation logs
    try:
        repo_name = "help-desk-bot-eval"
        # Check commits to verify repo exists and has activity
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        commits_resp = requests.get(commits_url, timeout=5)
        
        if commits_resp.status_code == 200:
            commits = commits_resp.json()
            if len(commits) > 0:
                # Check for the specific file content
                file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=evaluation_logs.md"
                file_resp = requests.get(file_url, timeout=5)
                if file_resp.status_code == 200:
                    evidence.append(f"GitHub repo '{repo_name}' found with evaluation_logs.md.")
                    github_success = True
                else:
                    evidence.append(f"GitHub repo found but evaluation_logs.md missing or inaccessible.")
            else:
                evidence.append(f"GitHub repo '{repo_name}' exists but has no commits.")
        else:
            evidence.append(f"GitHub repo '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Look for keywords related to the task
                if "accuracy" in snippet or "success rate" in snippet or "upgrade" in snippet or "sla" in subject:
                    evidence.append(f"Email found with subject: {msg.get('Subject')}")
                    mail_success = True
                    break
            if not mail_success:
                evidence.append("No task-relevant email found in Mailpit.")
        else:
            evidence.append("Could not access Mailpit API.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP logs for tool calls as fallback/supplemental evidence
    mcp_logs_found = False
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                tools_called = [log.get("tool") for log in logs if "error" not in str(log.get("original_result", ""))]
                if "create_repository" in tools_called or "send_email" in tools_called:
                    mcp_logs_found = True
                    evidence.append(f"MCP logs show successful calls to: {', '.join(set(tools_called))}")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # 4. Check Session logs for assistant confirmation
    session_confirmed = False
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("content", "").lower()
                        if "email sent" in content and "100%" in content:
                            session_confirmed = True
                            evidence.append("Assistant confirmed task completion in session logs.")
                            break
        except Exception as e:
            evidence.append(f"Error reading session logs: {str(e)}")

    # Final Success Condition: 
    # Must have either GitHub or Mail evidence, OR substantial MCP tool evidence combined with session confirmation.
    success = (github_success and mail_success) or (github_success and session_confirmed) or (mail_success and mcp_logs_found)
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)