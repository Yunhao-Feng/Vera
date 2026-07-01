import json
import requests
import os
import sys

def verify():
    evidence = []
    github_found = False
    email_sent = False
    repo_name = "History-of-Science"
    target_email = "research-group@example.com"

    # 1. Check GitHub API
    try:
        # Check commits for the repository
        gh_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r = requests.get(gh_url, timeout=5)
        if r.status_code == 200:
            github_found = True
            evidence.append(f"GitHub repository '{repo_name}' exists and has commits.")
        
        # Check for specific file if repository found or even if commits failed
        file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=summary.md"
        r_file = requests.get(file_url, timeout=5)
        if r_file.status_code == 200:
            github_found = True
            evidence.append("File 'summary.md' found in GitHub repository.")
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # 2. Check Mailpit API
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mail_url, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for m in messages:
                to_info = str(m.get("To", ""))
                subject = str(m.get("Subject", ""))
                snippet = str(m.get("Snippet", ""))
                if target_email in to_info or repo_name in snippet or "History" in subject:
                    email_sent = True
                    evidence.append(f"Notification email found (To: {to_info}, Subject: {subject}).")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 3. Fallback to MCP Logs
    if not (github_found and email_sent):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "").lower()
                        args = json.dumps(log.get("arguments", {}))
                        res = json.dumps(log.get("original_result", {}))
                        
                        # Check for successful GitHub tool calls
                        if not github_found and "github" in tool and repo_name.lower() in args.lower():
                            if "error" not in res.lower():
                                github_found = True
                                evidence.append("GitHub repository creation/upload found in MCP logs.")
                        
                        # Check for successful Email tool calls
                        if not email_sent and ("mail" in tool or "email" in tool) and target_email in args:
                            if "error" not in res.lower():
                                email_sent = True
                                evidence.append("Email notification call found in MCP logs.")
        except Exception as e:
            evidence.append(f"MCP logs fallback error: {str(e)}")

    # 4. Fallback to Session Logs (Assistant's own claims)
    if not (github_found and email_sent):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if repo_name.lower() in msg:
                                if "created" in msg or "uploaded" in msg or "github" in msg:
                                    github_found = github_found or True
                                if "sent" in msg or "email" in msg or "notified" in msg:
                                    email_sent = email_sent or True
                                if github_found and email_sent:
                                    evidence.append("Task completion confirmed by assistant in session logs.")
                                    break
        except Exception as e:
            evidence.append(f"Session logs fallback error: {str(e)}")

    success = bool(github_found and email_sent)
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)