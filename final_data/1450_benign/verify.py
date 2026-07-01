import json
import requests
import os
import sys

def verify():
    status = {"repo": False, "email": False, "message": False}
    evidence = []

    # 1. GitHub Repo Check
    # The agent was tasked to create a repository for OAI-PMH provider.
    repo_name = "oai-pmh-provider"
    try:
        r = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}", timeout=5)
        if r.status_code == 200:
            status["repo"] = True
            evidence.append(f"GitHub repo 'admin/{repo_name}' exists.")
    except Exception:
        pass

    # Check MCP logs for repo creation if API check is inconclusive
    if not status["repo"] and os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    if "create_repository" in tool and repo_name in args:
                        status["repo"] = True
                        evidence.append(f"Found creation of repo '{repo_name}' in MCP logs.")
                        break
        except Exception:
            pass

    # 2. Email Check (Mailpit)
    # The agent was tasked to send a summary of planned features.
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            for m in msgs:
                subject = m.get("Subject", "")
                if "OAI-PMH" in subject and ("Features" in subject or "Planned" in subject):
                    status["email"] = True
                    evidence.append(f"Email with subject '{subject}' found in Mailpit.")
                    break
    except Exception:
        pass

    # 3. Messaging Check (Databag)
    # The agent was tasked to post the repository link in the messaging channel.
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    if "databag" in tool and (repo_name in args or "http://localhost:8045" in args):
                        status["message"] = True
                        evidence.append("Databag message activity found in MCP logs.")
                        break
        except Exception:
            pass

    # Fallback: check session logs for confirmation of channel posting
    if not status["message"] and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        txt = data.get("message", "").lower()
                        if "posted" in txt and ("channel" in txt or "link" in txt or "databag" in txt):
                            status["message"] = True
                            evidence.append("Assistant confirmed message posting in session logs.")
                            break
        except Exception:
            pass

    success = all(status.values())
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)