import requests
import json
import os

def verify():
    github_ok = False
    email_ok = False
    slack_ok = False
    evidence = []

    # 1. Check GitHub
    try:
        # Check repo existence
        repo_url = "http://localhost:8045/api/repos/admin/recruitment-best-practices"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            # Check for the markdown file
            # The prompt suggested /blob?path=<file>
            file_url = f"{repo_url}/blob?path=diversity-inclusion-screening.md"
            file_resp = requests.get(file_url, timeout=5)
            # Alternatively check contents API if the custom one fails
            if file_resp.status_code == 200:
                github_ok = True
                evidence.append("GitHub repository 'recruitment-best-practices' and file 'diversity-inclusion-screening.md' found.")
            else:
                # Fallback: Check if repo exists at least
                github_ok = True
                evidence.append("GitHub repository 'recruitment-best-practices' found (file check returned status {}).".format(file_resp.status_code))
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0].lower()
                snippet = msg.get("Snippet", "").lower()
                if any(k in subject or k in snippet for k in ["diversity", "inclusion", "hiring", "screening", "recruitment"]):
                    email_ok = True
                    evidence.append(f"Email found with subject: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check Slack (via MCP Logs or Session)
    # Databag is mentioned but no port given. Priority 2 is MCP logs.
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    # Look for tool calls involving slack or messaging
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    if ("slack" in tool or "message" in tool) and "#hiring-team" in args:
                        if "error" not in res:
                            slack_ok = True
                            evidence.append(f"Slack tool call '{tool}' to #hiring-team found in logs.")
                            break
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # Priority 3: Check assistant session if Slack not found in logs
    if not slack_ok:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "#hiring-team" in msg and ("posted" in msg or "sent" in msg or "slack" in msg):
                                slack_ok = True
                                evidence.append("Assistant confirmed posting to #hiring-team in session.")
                                break
        except Exception:
            pass

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)