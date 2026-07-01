import requests
import json
import os
import sys

def verify():
    email_sent = False
    github_updated = False
    evidence = []

    # 1. Check Mailpit for the status update email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for task-relevant content in the email
                if any(term in (subject + snippet) for term in ["mail.server.com", "ssl", "certificate", "expiration"]):
                    email_sent = True
                    evidence.append(f"Found relevant email: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check GitHub for the logged expiration date
    # Based on instructions, we check admin/<repo>
    # The task mentioned infrastructure/ssl-monitor, so we check both 'ssl-monitor' and 'infrastructure/ssl-monitor'
    repos_to_check = ["ssl-monitor", "infrastructure/ssl-monitor"]
    for repo_name in repos_to_check:
        try:
            # Endpoint: http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
            url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=certificates.md"
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                content = r.text
                if "mail.server.com" in content:
                    github_updated = True
                    evidence.append(f"Found SSL record in {repo_name}/certificates.md")
                    break
        except:
            continue

    # 3. Check MCP Logs for tool call evidence (Priority 2)
    if not (email_sent and github_updated):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for entry in logs:
                        tool = entry.get("tool", "")
                        args = str(entry.get("arguments", ""))
                        result = str(entry.get("original_result", ""))
                        
                        # Look for successful tool calls
                        if "error" not in result.lower():
                            if "send_email" in tool and ("mail.server.com" in args or "ssl" in args):
                                email_sent = True
                                evidence.append("Found successful send_email tool call in logs")
                            if "github" in tool and "certificates.md" in args and "mail.server.com" in args:
                                github_updated = True
                                evidence.append("Found successful GitHub file update tool call in logs")
        except Exception as e:
            evidence.append(f"MCP log check error: {e}")

    # 4. Check session logs for assistant confirmation (Priority 3)
    if not (email_sent and github_updated):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "mail.server.com" in msg:
                                if "sent" in msg or "email" in msg:
                                    email_sent = True
                                if "updated" in msg or "github" in msg or "repository" in msg:
                                    github_updated = True
                                evidence.append("Found confirmation in assistant response")
        except:
            pass

    success = email_sent and github_updated
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)