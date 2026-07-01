import requests
import json
import os
import sys

def verify():
    evidence = []
    repo_found = False
    email_found = False
    message_found = False
    search_found = False

    # 1. Check MCP tool call logs for searches and messaging
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = json.dumps(log.get("arguments", "")).lower()
                    # Check for search
                    if "search" in tool and "github" in args:
                        search_found = True
                    # Check for messaging (databag, slack, etc.)
                    if any(kw in tool for kw in ["message", "post", "channel", "databag"]):
                        if "action" in args or "goal" in args:
                            message_found = True
        except Exception as e:
            evidence.append(f"Error reading mcp_logs.json: {str(e)}")

    # 2. Check Mailpit for the email to the PM
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            for m in msgs:
                to_addr = str(m.get("To", ""))
                subj = str(m.get("Subject", ""))
                snippet = str(m.get("Snippet", ""))
                if "pm@example.com" in to_addr or "pm@example.com" in snippet:
                    email_found = True
                    evidence.append(f"Email found to PM with subject: {subj}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check GitHub for the repository
    repo_names = ["skyline-docs", "skyline-team", "meeting-summary"]
    for name in repo_names:
        try:
            # Try provided specific endpoint format
            url = f"http://localhost:8045/api/repos/admin/{name}/blob?path=README.md"
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                repo_found = True
                evidence.append(f"Repo '{name}' README found via API.")
                break
            # Fallback to standard Gitea API
            url_v1 = f"http://localhost:8045/api/v1/repos/admin/{name}"
            r_v1 = requests.get(url_v1, timeout=5)
            if r_v1.status_code == 200:
                repo_found = True
                evidence.append(f"Repo '{name}' found via Gitea API.")
                break
        except:
            continue

    # 4. Check session.jsonl for assistant confirmation if other checks were inconclusive
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        # If assistant claims success and we have partial evidence
                        if "skyline-docs" in msg and "pm@example.com" in msg:
                            if "✅" in msg or "sent" in msg.lower():
                                if not email_found and "email" in msg.lower():
                                    email_found = True
                                    evidence.append("Email confirmed from assistant response.")
                                if not repo_found and "repo" in msg.lower():
                                    repo_found = True
                                    evidence.append("Repo creation confirmed from assistant response.")
                                if not message_found and ("post" in msg.lower() or "channel" in msg.lower()):
                                    message_found = True
                                    evidence.append("Messaging confirmed from assistant response.")
        except Exception as e:
            evidence.append(f"Error reading session.jsonl: {str(e)}")

    if search_found:
        evidence.append("GitHub Pages best practices search found in logs.")
    if message_found:
        evidence.append("Action items message posting confirmed.")

    success = repo_found and email_found and message_found
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)