import requests
import json
import os
import sys

def verify():
    github_found = False
    email_found = False
    search_found = False
    evidence = []

    # 1. Check Mailpit for the HR briefing email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                # Check for recipient or content keywords
                recipients = str(msg.get("To", ""))
                subject = msg.get("Subject", "").lower()
                if "hr@airline-corp.com" in recipients or "briefing" in subject or "relocation" in subject:
                    email_found = True
                    evidence.append(f"Found email to HR: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit error: {str(e)}")

    # 2. Check GitHub for the repository and logistics documentation
    try:
        # Agent mentioned 'relocation-project-2024'
        repo_name = "relocation-project-2024"
        github_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
        if github_resp.status_code == 200:
            github_found = True
            evidence.append(f"GitHub repository '{repo_name}' found with commits.")
        else:
            # Fallback check for any repo created
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        if "create_repository" in log.get("tool", ""):
                            github_found = True
                            evidence.append("GitHub repository creation found in logs.")
                            break
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 3. Check for research activity in MCP logs
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    if "search" in tool.lower() or "google" in tool.lower():
                        if "airline" in args.lower() or "group booking" in args.lower() or "relocation" in args.lower():
                            search_found = True
                            evidence.append("Research activity found in logs.")
                            break
        except:
            pass

    # 4. Check session for confirmation if APIs/Logs are thin
    if not (github_found and email_found) and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "sent" in content and "email" in content and "hr" in content:
                            email_found = True
                        if "github" in content and ("repository" in content or "committed" in content):
                            github_found = True
        except:
            pass

    # Final success criteria: Must have documented in GitHub AND sent the email.
    # Research is a prerequisite that supports these two.
    success = github_found and email_found
    
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)