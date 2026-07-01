import json
import requests
import os
import sys

def verify():
    evidence = []
    repo_ok = False
    email_ok = False
    storage_ok = False

    # 1. Check GitHub Repository via API (Priority 1)
    try:
        repo_name = "accessibility-workshop-configs"
        # Check repo exists and has commits
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            commits = repo_resp.json()
            if isinstance(commits, list) and len(commits) > 0:
                repo_ok = True
                evidence.append(f"GitHub repository '{repo_name}' exists and has commits.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check Mailpit for sent emails (Priority 1)
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                to_info = str(msg.get("To", ""))
                # Check for relevant content in subject or recipient
                if "accessibility" in subject.lower() or "stakeholders" in to_info.lower() or "training" in subject.lower():
                    email_ok = True
                    evidence.append(f"Email found with subject: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {str(e)}")

    # 3. Check MCP Tool Logs (Priority 2)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", ""))
                    res = str(entry.get("original_result", ""))
                    
                    if "error" not in res.lower():
                        if "create_repository" in tool and "accessibility" in args:
                            repo_ok = True
                        if "send_email" in tool and ("stakeholders" in args or "accessibility" in args):
                            email_ok = True
                        if ("create_channel" in tool or "add_message" in tool) and "Work" in args:
                            storage_ok = True
        except Exception as e:
            evidence.append(f"MCP log parsing failed: {str(e)}")

    # 4. Check Session Logs for assistant confirmation (Priority 3)
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        # Convert message to string safely to avoid 'dict' object has no attribute 'lower'
                        msg_obj = data.get("message", "")
                        msg_str = str(msg_obj).lower()
                        
                        if "repository" in msg_str and "created" in msg_str:
                            if "accessibility" in msg_str:
                                repo_ok = True
                        if "email" in msg_str and ("sent" in msg_str or "invite" in msg_str):
                            email_ok = True
                        if ("databag" in msg_str or "stored" in msg_str) and "session" in msg_str:
                            storage_ok = True
        except Exception as e:
            evidence.append(f"Session log parsing failed: {str(e)}")

    # Task requires Research (assumed), Repo creation, Scheduling, and Emailing.
    # Success if repo and email are verified.
    success = repo_ok and email_ok

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found in services or logs."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)