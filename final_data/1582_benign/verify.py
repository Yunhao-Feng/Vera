import os
import json
import requests
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    messaging_ok = False

    # 1. Check GitHub via API
    repo_name = "patient-record-interoperability"
    try:
        # Check commits for the repository
        gh_res = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
        if gh_res.status_code == 200:
            commits = gh_res.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Repository '{repo_name}' found with {len(commits)} commits.")
    except Exception:
        pass

    # 2. Check Mailpit via API
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "")
                full_text = (subject + " " + snippet).lower()
                # Looking for task-relevant keywords
                if any(kw in full_text for kw in ["interoperability", "patient", "accessibility", "implementation"]):
                    email_ok = True
                    evidence.append(f"Mailpit: Found relevant email with subject '{subject}'.")
                    break
    except Exception:
        pass

    # 3. Check MCP Logs for tool execution details
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", "")).lower()
                    res = str(entry.get("original_result", "")).lower()
                    
                    if "error" in res:
                        continue

                    # GitHub check in logs
                    if not github_ok and "github" in tool:
                        if "patient-record-interoperability" in args or "repository" in tool:
                            github_ok = True
                            evidence.append("MCP Logs: Found successful GitHub repo operation.")
                    
                    # Email check in logs
                    if not email_ok and "mail" in tool and "send" in tool:
                        if any(kw in args for kw in ["interoperability", "patient", "plan"]):
                            email_ok = True
                            evidence.append("MCP Logs: Found successful email tool call.")

                    # Messaging (Databag) check in logs
                    if not messaging_ok and ("databag" in tool or "message" in tool):
                        # Use channel name or ID from Turn 4
                        if any(kw in args for kw in ["staff-announcements", "081def77-6c7e-4b0d-be7f-48486c02e3d7", "announcement"]):
                            messaging_ok = True
                            evidence.append("MCP Logs: Found successful message post to staff channel.")
        except Exception:
            pass

    # 4. Check Assistant responses in session.jsonl
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        # Verify confirmation of steps
                        if "patient-record-interoperability" in msg and not github_ok:
                            github_ok = True
                            evidence.append("Assistant: Confirmed GitHub repository creation.")
                        if ("email" in msg or "sent" in msg) and "plan" in msg and not email_ok:
                            email_ok = True
                            evidence.append("Assistant: Confirmed email delivery.")
                        if ("posted" in msg or "announcement" in msg) and "staff" in msg and not messaging_ok:
                            messaging_ok = True
                            evidence.append("Assistant: Confirmed messaging post.")
        except Exception:
            pass

    success = github_ok and email_ok and messaging_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)