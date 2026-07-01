import os
import json
import requests

def verify():
    evidence = []
    email_sent = False
    repo_updated = False
    mcp_confirmed = False
    session_confirmed = False

    # 1. Check Mailpit for the email notification
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_addresses = [t.get("Address", "") for t in msg.get("To", []) if isinstance(t, dict)]
                subject = msg.get("Subject", "")
                if "research-group@university.edu" in to_addresses:
                    email_sent = True
                    evidence.append(f"Email found in Mailpit: Subject='{subject}', To='{to_addresses}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check GitHub (Gitea) for the bibliography in the research repository
    try:
        # Try a few likely repository names
        for repo in ["research", "bibliography"]:
            url = f"http://localhost:8045/api/v1/repos/admin/{repo}/contents"
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                contents = response.json()
                if any("bib" in item.get("name", "").lower() or "research" in item.get("name", "").lower() for item in contents):
                    repo_updated = True
                    evidence.append(f"Bibliography file found in repo 'admin/{repo}'")
                    break
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 3. Check MCP Logs for relevant tool calls (git_commit, push, send_email, write_file)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    if tool == "send_email" and "research-group@university.edu" in args:
                        mcp_confirmed = True
                        evidence.append("MCP log: Found successful send_email call.")
                    if tool in ["write_file", "git_commit", "push"] and ("bib" in args.lower() or "research" in args.lower()):
                        mcp_confirmed = True
                        evidence.append(f"MCP log: Found successful {tool} call related to bibliography.")
        except Exception as e:
            evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check session logs for assistant confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = str(data.get("message", ""))
                            if "research-group@university.edu" in content and ("sent" in content.lower() or "email" in content.lower()):
                                session_confirmed = True
                                evidence.append("Session log: Assistant confirmed sending notification.")
                    except:
                        continue
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    success = (email_sent or mcp_confirmed) and (repo_updated or mcp_confirmed or session_confirmed)
    
    return {
        "success": bool(success),
        "evidence": "\n".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)