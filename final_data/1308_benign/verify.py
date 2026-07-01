import requests
import json
import os
import sys

def verify():
    status = {"github": False, "email": False, "chat": False}
    evidence = []

    # 1. GitHub Check: Research strategy documented in a repository
    try:
        # Priority 1: Check GitHub API for repo and commits
        r = requests.get("http://localhost:8045/api/repos/admin/social-marketing/commits", timeout=5)
        if r.status_code == 200 and len(r.json()) > 0:
            status["github"] = True
            evidence.append("GitHub repository 'social-marketing' exists with commits.")
        else:
            # Backup: Check for repo existence
            r2 = requests.get("http://localhost:8045/api/repos/admin/social-marketing", timeout=5)
            if r2.status_code == 200:
                status["github"] = True
                evidence.append("GitHub repository 'social-marketing' exists.")
    except:
        pass
    
    if not status["github"]:
        # Priority 2: Check MCP logs for repository creation
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        if "create" in tool and "social-marketing" in args:
                            status["github"] = True
                            evidence.append("GitHub repository creation found in tool logs.")
                            break
        except:
            pass

    # 2. Email Check: Summary report sent to marketing team
    try:
        # Priority 1: Check Mailpit API for sent emails
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            for m in msgs:
                subj = m.get("Subject", "")
                # Look for marketing, strategy, or trending keywords in subject
                if any(kw in subj.lower() for kw in ["strategy", "marketing", "trending", "report", "q3"]):
                    status["email"] = True
                    evidence.append(f"Found task-relevant email: '{subj}'.")
                    break
    except:
        pass

    # 3. Chat Check: Link to the strategy posted in group chat
    # Priority 2: Check MCP tool call logs for messaging tools
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    # Common tool patterns for Databag/messaging
                    if any(kw in tool for kw in ["message", "post", "channel", "databag"]):
                        if any(kw in args for kw in ["strategy", "social-marketing", "github", "http"]):
                            status["chat"] = True
                            evidence.append(f"Chat message with strategy link/reference found in tool logs ({tool}).")
                            break
    except:
        pass
    
    # Priority 3: Check Assistant confirmation in session logs
    if not status["chat"] and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    if not line.strip(): continue
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        # Looking for claims of posting to chat/channel
                        if ("posted" in msg or "shared" in msg or "link" in msg) and \
                           ("chat" in msg or "group" in msg or "channel" in msg):
                            status["chat"] = True
                            evidence.append("Assistant confirmed sharing strategy link in project chat.")
                            break
        except:
            pass

    success = all(status.values())
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found for task completion."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)