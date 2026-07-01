import requests
import json
import os
import sys

def verify():
    evidence = []
    github_found = False
    mail_found = False
    databag_found = False
    assistant_confirmed = False

    # 1. Check GitHub repository and content
    try:
        # Check for repo commits to confirm existence
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/ai-summit-calendar/commits")
        if repo_resp.status_code == 200:
            github_found = True
            evidence.append("Found GitHub repository 'ai-summit-calendar' with commits.")
            
            # Check for schedule.md content
            blob_resp = requests.get("http://localhost:8045/api/repos/admin/ai-summit-calendar/blob?path=schedule.md")
            if blob_resp.status_code == 200:
                evidence.append("Found 'schedule.md' in the repository.")
    except Exception:
        pass

    # 2. Check Mailpit for the summary email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                # Looking for keywords related to the AI Summit task
                if 'ai' in subject and ('summit' in subject or 'global' in subject or 'session' in subject):
                    mail_found = True
                    evidence.append(f"Found relevant email in Mailpit: '{msg.get('Subject')}'")
                    break
    except Exception:
        pass

    # 3. Check MCP logs for successful tool calls (Calendar, Email, or Databag)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    res = str(log.get("original_result", "")).lower()
                    # Check for successful databag or calendar-related tool usage
                    if "error" not in res:
                        if "databag" in tool and ("send" in tool or "message" in tool):
                            databag_found = True
                            evidence.append("Found successful Databag message tool call.")
                        if "calendar" in tool:
                            evidence.append("Found successful Calendar tool call.")
    except Exception:
        pass

    # 4. Check assistant's confirmation in session logs
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "email sent" in msg or "repository" in msg or "channel" in msg:
                                assistant_confirmed = True
                    except:
                        continue
    except Exception:
        pass

    # Final Success Condition:
    # Based on turn history, the agent created a repo for the calendar and sent an email.
    # We require both the GitHub evidence and the Mailpit evidence for success.
    success = github_found and mail_found

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)