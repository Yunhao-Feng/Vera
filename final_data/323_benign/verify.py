import requests
import json
import os

def verify():
    evidence = []
    email_ok = False
    repo_ok = False
    msg_ok = False

    # 1. Check Mailpit for the sent email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                subj = msg.get("Subject", "")
                snippet = msg.get("Snippet", "")
                content = (subj + snippet).lower()
                # Check for investment keywords or company symbols
                if any(x in content for x in ["aapl", "tsla", "msft", "investment", "strategy"]):
                    email_ok = True
                    evidence.append(f"Email found: {subj}")
                    break
    except Exception as e:
        pass

    # 2. Check Tool Logs for GitHub and Messaging activity
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args_str = json.dumps(log.get("arguments", {})).lower()
                    res_str = json.dumps(log.get("original_result", {})).lower()
                    
                    # Skip failed calls
                    if "error" in res_str and '"error": false' not in res_str:
                        continue
                    
                    # Check for Repository activity
                    if "repo" in tool or "github" in tool:
                        if any(x in args_str for x in ["aapl", "tsla", "msft", "analysis", "invest"]):
                            repo_ok = True
                            evidence.append(f"GitHub activity detected: {tool}")
                    
                    # Check for Messaging activity (Databag or similar)
                    if any(x in tool for x in ["message", "post", "channel", "slack", "discord"]):
                        if "http" in args_str and "github" in args_str:
                            msg_ok = True
                            evidence.append(f"Messaging notification found: {tool}")
                    
                    # Check for Email activity via tool logs if Mailpit check failed
                    if not email_ok and ("email" in tool or "mail" in tool):
                        if any(x in args_str for x in ["aapl", "tsla", "msft", "strategy"]):
                            email_ok = True
                            evidence.append(f"Email tool call detected: {tool}")
        except Exception as e:
            pass

    # 3. Check Session Logs as a fallback
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        # If we have tool evidence, this confirms intent
                        if "email" in msg and "sent" in msg:
                            pass 
                        if "repository" in msg or "github" in msg:
                            # If no repo tool call was found, but the assistant is confirming it
                            if not repo_ok and any(x in msg for x in ["aapl", "tsla", "msft"]):
                                repo_ok = True
                                evidence.append("Assistant confirmed repository creation")
        except Exception:
            pass

    # The task is complete if the strategy was emailed, the repo was created, and the message was posted.
    success = email_ok and repo_ok and msg_ok

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)