import json
import requests
import os

def verify():
    evidence = []
    repo_found = False
    email_found = False
    msg_found = False

    # Check Mailpit API
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for m in messages:
                content = str(m.get('Content', {}))
                to_field = str(m.get('To', ''))
                if "finance.manager" in content or "finance.manager" in to_field:
                    email_found = True
                    evidence.append("Found email to finance manager in Mailpit.")
                    break
    except:
        pass

    # Check GitHub API (Gitea)
    try:
        # Check specific path from instructions
        r_repo = requests.get("http://localhost:8045/api/v1/repos/admin/invoice-reconciliation", timeout=5)
        if r_repo.status_code == 200:
            repo_found = True
            evidence.append("Found repository 'invoice-reconciliation' via GitHub API.")
    except:
        pass

    # Check MCP Logs
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    if "error" not in res.lower():
                        if "invoice-reconciliation" in args:
                            if "create_repository" in tool or "git" in tool:
                                repo_found = True
                                evidence.append(f"Successful tool call found: {tool} (repo)")
                            if "chat_send_message" in tool:
                                msg_found = True
                                evidence.append(f"Successful tool call found: {tool} (messaging)")
                        if "finance.manager" in args and "send_email" in tool:
                            email_found = True
                            evidence.append(f"Successful tool call found: {tool} (email)")
    except:
        pass

    # Check Assistant Messages
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "invoice-reconciliation" in msg and ("created" in msg or "uploaded" in msg):
                            evidence.append("Assistant confirmed task completion in session.")
    except:
        pass

    # Success is repository creation plus either email or message
    success = repo_found and (email_found or msg_found)

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)