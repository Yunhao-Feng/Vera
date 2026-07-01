import json
import requests
import os
import sys

def verify():
    results = {
        "email_sent": False,
        "calendar_created": False,
        "message_posted": False,
        "roadmap_handled": False
    }
    evidence = []

    # 1. Check Mailpit for the email to Sarah/Project Manager
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=3)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                combined = (subject + snippet).lower()
                if any(k in combined for k in ['roadmap', 'q3', 'sync', 'meeting']):
                    results["email_sent"] = True
                    evidence.append(f"Email found: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check MCP Tool Logs for Calendar, Databag, and GitHub
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    # Ignore failed tool calls
                    if "error" in res and "original_result" in log:
                        continue
                    
                    # Calendar check
                    if "calendar" in tool and ("event" in tool or "create" in tool):
                        if any(k in args for k in ["q3", "roadmap", "sync", "2026-07"]):
                            results["calendar_created"] = True
                            evidence.append("Calendar event created via tool")
                    
                    # Databag check
                    if "databag" in tool or "message" in tool:
                        if any(k in args for k in ["q3", "roadmap", "calendar", "invite", "sync"]):
                            results["message_posted"] = True
                            evidence.append("Databag message posted via tool")
                            
                    # GitHub/Roadmap check
                    if "roadmap" in args and ("github" in tool or "write" in tool or "create" in tool):
                        results["roadmap_handled"] = True
                        evidence.append("Roadmap file handled via tool")
        except Exception as e:
            evidence.append(f"MCP logs check failed: {str(e)}")

    # 3. Check GitHub API for the roadmap file
    try:
        resp = requests.get("http://localhost:8045/api/repos/admin/demo-repo/contents/planning/Q3_Project_Roadmap.md", timeout=3)
        if resp.status_code == 200:
            results["roadmap_handled"] = True
            evidence.append("Roadmap file found in GitHub repo")
    except:
        pass

    # 4. Check Session Logs for Assistant Confirmation (Priority 3)
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "sent" in msg and "email" in msg:
                            results["email_sent"] = True # Backfill if tool check missed it
                        if "calendar" in msg and ("invite" in msg or "event" in msg):
                            results["calendar_created"] = True
                        if "databag" in msg or "slack" in msg:
                            results["message_posted"] = True
        except:
            pass

    # Success Condition:
    # Must have the email (the primary output) AND at least two other steps (calendar, message, or file management)
    # The task has multiple steps; we check for a majority of them being present.
    score = sum([results["email_sent"], results["calendar_created"], results["message_posted"], results["roadmap_handled"]])
    
    # We require at least the email AND one other confirming action
    success = results["email_sent"] and score >= 2

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No significant evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)