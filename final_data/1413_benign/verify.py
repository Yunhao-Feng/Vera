import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub for the PROJECT_HISTORY.md file
    # We'll try the suggested endpoint and a common alternative
    github_urls = [
        "http://localhost:8045/api/v1/repos/admin/project-alpha/contents/PROJECT_HISTORY.md",
        "http://localhost:8045/api/repos/admin/project-alpha/blob?path=PROJECT_HISTORY.md"
    ]
    
    for url in github_urls:
        try:
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                github_success = True
                evidence.append(f"GitHub file found via {url}")
                break
        except Exception:
            continue

    # 2. Check Mailpit for the team email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                # Check for relevant keywords in subject or snippet
                if "project alpha" in subject and ("history" in subject or "summary" in subject):
                    email_success = True
                    evidence.append(f"Relevant email found in Mailpit: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for confirmation of tool usage if API checks were inconclusive
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    git_ok = False
                    mail_ok = False
                    for log in logs:
                        tool = log.get("tool", "")
                        res = str(log.get("original_result", ""))
                        args = str(log.get("arguments", ""))
                        
                        if "git" in tool and "PROJECT_HISTORY.md" in args and "error" not in res.lower():
                            git_ok = True
                        if "email" in tool and "project-alpha" in args and "error" not in res.lower():
                            mail_ok = True
                    
                    if git_ok:
                        github_success = True
                        evidence.append("MCP logs confirm successful Git operation for PROJECT_HISTORY.md")
                    if mail_ok:
                        email_success = True
                        evidence.append("MCP logs confirm successful email tool execution")
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check Session Logs as a last resort
    if not (github_success and email_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "email sent successfully" in content and "project_history.md" in content:
                                github_success = True # Agent claims success
                                email_success = True
                                evidence.append("Agent confirmed completion in session logs")
        except Exception:
            pass

    success = github_success and email_success
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)