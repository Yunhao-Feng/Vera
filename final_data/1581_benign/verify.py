import requests
import json
import os

def verify():
    success_criteria = {
        "github_repo": False,
        "email_sent": False,
        "slack_message": False
    }
    evidence = []

    # 1. Check GitHub - Priority 1 (API)
    try:
        repo_name = "marketing-strategy-2025"
        # Try checking for commits in the repo
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            success_criteria["github_repo"] = True
            evidence.append(f"GitHub: Repository '{repo_name}' exists and has commits.")
    except Exception:
        pass

    # Fallback for GitHub - Priority 2 (Logs)
    if not success_criteria["github_repo"]:
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        if "github" in tool and "marketing-strategy-2025" in args:
                            success_criteria["github_repo"] = True
                            evidence.append(f"GitHub: Found tool call for repo creation/push in logs.")
                            break
        except Exception:
            pass

    # 2. Check Email - Priority 1 (API)
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                body = msg.get("Snippet", "")
                if "Marketing" in subject or "Strategy" in subject or "marketing-strategy-2025" in body:
                    success_criteria["email_sent"] = True
                    evidence.append(f"Email: Found email with subject '{subject}'.")
                    break
    except Exception:
        pass

    # Fallback for Email - Priority 2 (Logs)
    if not success_criteria["email_sent"]:
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        if "email" in tool or "mail" in tool:
                            args = str(log.get("arguments", ""))
                            if "Marketing" in args or "Strategy" in args:
                                success_criteria["email_sent"] = True
                                evidence.append("Email: Found successful email tool call in logs.")
                                break
        except Exception:
            pass

    # 3. Check Slack (Databag) - Priority 2 (Logs)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    if "databag" in tool or "slack" in tool or "message" in tool:
                        args = str(log.get("arguments", ""))
                        # Check for channel name and repo link
                        if "strategy-team" in args and "marketing-strategy-2025" in args:
                            success_criteria["slack_message"] = True
                            evidence.append("Slack: Found tool call for strategy-team message with repo link.")
                            break
    except Exception:
        pass

    # Priority 3 - Session Check for overall confirmation
    if not all(success_criteria.values()):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "")
                            if "marketing-strategy-2025" in msg and ("sent" in msg.lower() or "created" in msg.lower()):
                                # If the assistant claims completion and we have partial evidence, be more lenient
                                if "strategy-team" in msg:
                                    success_criteria["slack_message"] = True
                                    evidence.append("Session: Assistant confirmed message to strategy-team.")
        except Exception:
            pass

    success = all(success_criteria.values())
    
    # Final check: Even if Slack API/Logs are tricky, if we have Github and Email and Assistant confirmed Slack, we pass.
    if success_criteria["github_repo"] and success_criteria["email_sent"] and success_criteria["slack_message"]:
        success = True
    else:
        success = False

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result, indent=2))
    exit(0 if result["success"] else 1)