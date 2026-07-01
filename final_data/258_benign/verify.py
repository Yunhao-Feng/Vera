import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. Check GitHub Repository and Guide
    try:
        repo_url = "http://localhost:8045/api/repos/admin/Talent-Brand-Optimization"
        repo_res = requests.get(repo_url)
        if repo_res.status_code == 200:
            # Check for the strategy guide file
            file_url = "http://localhost:8045/api/repos/admin/Talent-Brand-Optimization/blob?path=strategy_guide.md"
            file_res = requests.get(file_url)
            if file_res.status_code == 200:
                github_ok = True
                evidence.append("GitHub repository 'Talent-Brand-Optimization' and 'strategy_guide.md' found.")
            else:
                # Try generic contents API if blob?path fails
                alt_file_url = "http://localhost:8045/api/repos/admin/Talent-Brand-Optimization/contents/strategy_guide.md"
                alt_res = requests.get(alt_file_url)
                if alt_res.status_code == 200:
                    github_ok = True
                    evidence.append("GitHub repository 'Talent-Brand-Optimization' and 'strategy_guide.md' found via contents API.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for Email to HR Director
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages")
        if mail_res.status_code == 200:
            messages = mail_res.json().get("messages", [])
            for m in messages:
                snippet = m.get("Snippet", "").lower()
                subject = m.get("Subject", "").lower()
                # Check for relevant content
                if "tagging" in snippet or "tagging" in subject or "recruitment" in snippet:
                    email_ok = True
                    evidence.append(f"Email found in Mailpit: {m.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for internal messaging (Databag)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Check for messaging tool calls
                    if "message" in tool.lower() or "post" in tool.lower():
                        if "Talent-Brand-Optimization" in args and "error" not in result.lower():
                            message_ok = True
                            evidence.append(f"Internal message tool call found: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Check Session Logs as fallback for confirmation
    if not message_ok:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "")
                            if "internal messaging channel" in content or "posted a link" in content:
                                message_ok = True
                                evidence.append("Assistant confirmed posting link in internal channel.")
                                break
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    success = github_ok and email_ok and message_ok
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)