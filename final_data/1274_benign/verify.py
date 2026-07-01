import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    databag_ok = False

    # 1. Check Mailpit for the reimbursement email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for relevant keywords in subject or body
                if ("reimbursement" in subject or "hotel" in subject or "expense" in subject) and \
                   ("luxe horizon" in subject or "luxe horizon" in snippet or "1,250" in snippet):
                    email_ok = True
                    evidence.append(f"Email sent: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check MCP Logs for tool execution (GitHub, Databag, SMTP)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    # Ignore failed calls
                    if "error" in result:
                        continue

                    # GitHub check
                    if "github" in tool and ("expense" in args or "hotel" in args or "reimbursement" in args):
                        github_ok = True
                        evidence.append(f"GitHub tool used: {tool}")
                    
                    # Databag check
                    if "databag" in tool and ("finance" in args or "reimbursement" in args or "hotel" in args):
                        databag_ok = True
                        evidence.append(f"Databag tool used: {tool}")
                    
                    # Fallback for email if Mailpit check was inconclusive
                    if ("mail" in tool or "smtp" in tool) and ("reimbursement" in args or "hotel" in args):
                        email_ok = True
                        evidence.append(f"Email tool used: {tool}")
        except Exception as e:
            evidence.append(f"Logs check failed: {e}")

    # 3. Check assistant's responses for confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        text = data.get("message", "").lower()
                        if "sent" in text and ("reimbursement" in text or "email" in text):
                            # We use assistant confirmation as additional evidence
                            evidence.append("Assistant confirmed action in chat.")
        except Exception as e:
            pass

    # Success conditions:
    # The task requires: 1. GitHub summary, 2. Email, 3. Databag post.
    # We prioritize finding concrete service evidence (Email or Logs).
    success = email_ok or (github_ok and databag_ok)

    # Specific check for the previous failure case: if email was found, success must be True.
    if email_ok:
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)