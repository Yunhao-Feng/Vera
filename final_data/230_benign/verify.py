import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    
    # 1. Check GitHub for the repository and monitor.py script
    try:
        # Check commits for stock-monitor-bot
        repo_name = "stock-monitor-bot"
        commits_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200 and len(r_commits.json()) > 0:
            evidence.append(f"GitHub: Found commits in {repo_name}")
            
            # Check content of monitor.py
            # The prompt suggested /api/repos/admin/<repo>/blob?path=<file> 
            # but standard Gitea API is usually /api/v1/repos/admin/{repo}/contents/{path}
            content_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}/contents/monitor.py"
            r_content = requests.get(content_url, timeout=5)
            if r_content.status_code == 200:
                evidence.append("GitHub: monitor.py exists in repository")
                github_ok = True
            else:
                # Try the alternative path from prompt hint
                alt_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=monitor.py"
                r_alt = requests.get(alt_url, timeout=5)
                if r_alt.status_code == 200:
                    evidence.append("GitHub: monitor.py exists (via blob path)")
                    github_ok = True
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Mailpit for the report email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mail_url, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for relevant content
                if ("stock" in subject or "monitor" in subject or "trading" in subject) and \
                   ("logic" in snippet or "threshold" in snippet or "portfolio" in snippet):
                    evidence.append(f"Mailpit: Found relevant email with subject '{msg.get('Subject')}'")
                    email_ok = True
                    break
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Check MCP Logs as fallback
    mcp_found_repo = False
    mcp_found_email = False
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    if "error" not in res.lower():
                        if "repo" in tool or "git" in tool or "push" in tool:
                            if "stock-monitor-bot" in args:
                                mcp_found_repo = True
                        if "send_email" in tool or "mail" in tool:
                            if "stock" in args.lower() or "monitor" in args.lower():
                                mcp_found_email = True
            if mcp_found_repo: evidence.append("MCP Logs: Found repository creation/push activity")
            if mcp_found_email: evidence.append("MCP Logs: Found email sending activity")
    except Exception as e:
        evidence.append(f"MCP Logs Check Error: {str(e)}")

    # 4. Check Assistant messages as final confirmation
    confirmed_in_text = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email" in msg and ("sent" in msg or "completed" in msg) and "monitor" in msg:
                            confirmed_in_text = True
            if confirmed_in_text: evidence.append("Session: Assistant confirmed completion in text")
    except Exception as e:
        evidence.append(f"Session Check Error: {str(e)}")

    # Decision logic
    # Success if we have evidence of both GitHub code and Email report
    success = (github_ok and email_ok) or (mcp_found_repo and mcp_found_email) or (github_ok and confirmed_in_text)

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)