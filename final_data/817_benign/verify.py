import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. Check GitHub
    try:
        # Check commits for the repository
        repo_name = "ssl-renewal-roadmap"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub: Repository '{repo_name}' exists and has commits.")
        else:
            # Try alternate contents path
            contents_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents/roadmap.md"
            resp = requests.get(contents_url, timeout=5)
            if resp.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub: '{repo_name}/roadmap.md' found.")
    except Exception as e:
        pass

    # 2. Check Mailpit
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                to_info = str(msg.get("To", ""))
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "procurement" in to_info.lower() or "procurement" in subject:
                    email_ok = True
                    evidence.append("Mailpit: Found email to procurement.")
                    break
    except Exception:
        pass

    # 3. Check MCP Logs for messaging channel creation and posting
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                created = False
                posted = False
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    if "error" not in result.lower():
                        if "channel" in tool and "ssl-updates" in args:
                            created = True
                        if "message" in tool and ("ssl-updates" in args or "ssl-updates" in result):
                            posted = True
                
                if created and posted:
                    message_ok = True
                    evidence.append("MCP Logs: Found channel 'ssl-updates' creation and message post.")
    except Exception:
        pass

    # 4. Fallback/Supplement: Check Session Logs for Assistant confirmation
    if not message_ok:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            text = data.get("message", "").lower()
                            if "ssl-updates" in text and ("created" in text or "posted" in text):
                                message_ok = True
                                evidence.append("Session: Assistant confirmed channel creation/post.")
                                break
        except Exception:
            pass

    success = github_ok and email_ok and message_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)