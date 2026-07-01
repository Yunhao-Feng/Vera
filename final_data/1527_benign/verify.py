import json
import requests
import os

def verify():
    evidence = []
    email_found = False
    github_found = False
    message_found = False
    assistant_confirmed = False

    # 1. Check Mailpit for the email
    try:
        mail_response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "postoperative" in snippet or "postoperative" in subject or "guideline" in snippet:
                    email_found = True
                    evidence.append(f"Email found: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check MCP Logs for tool activity
    repo_name = None
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check GitHub activity
                    if tool and "github" in tool.lower() and ("repo" in args or "file" in args):
                        if "postoperative" in args.lower() or "guideline" in args.lower():
                            github_found = True
                            evidence.append(f"GitHub tool call found: {tool}")
                            # Try to extract repo name if possible
                            if "repository" in args:
                                try:
                                    # Very basic extraction
                                    repo_name = log.get("arguments", {}).get("repository")
                                except: pass
                    
                    # Check Messaging activity
                    if tool and ("slack" in tool.lower() or "message" in tool.lower() or "databag" in tool.lower()):
                        if "postoperative" in args.lower() or "guideline" in args.lower():
                            message_found = True
                            evidence.append(f"Messaging tool call found: {tool}")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 3. Check GitHub API if repo_name was found
    if repo_name:
        try:
            gh_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            gh_res = requests.get(gh_url, timeout=5)
            if gh_res.status_code == 200:
                github_found = True
                evidence.append(f"GitHub repo verified via API: {repo_name}")
        except:
            pass

    # 4. Check session.jsonl for assistant's confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email sent" in content or "all done" in content or "posted" in content:
                            if "postoperative" in content or "guideline" in content:
                                assistant_confirmed = True
                                evidence.append("Assistant confirmed task completion in session logs.")
    except Exception as e:
        evidence.append(f"Session logs check failed: {e}")

    # Task requires: 1. Guideline retrieval (implied by others), 2. GitHub report, 3. Email, 4. Messaging update.
    # We check for Email, GitHub, and Messaging.
    
    success = (email_found and (github_found or message_found)) or (assistant_confirmed and (email_found or github_found or message_found))
    
    return {
        "success": bool(success),
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)