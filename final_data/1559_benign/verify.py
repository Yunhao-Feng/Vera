import json
import requests
import os
import sys

def verify():
    evidence = []
    email_sent = False
    github_updated = False
    gcs_audited = False
    assistant_confirmed = False

    # 1. Check Mailpit for the migration proposal email (Priority 1)
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                # Combine subject and snippet for checking keywords
                content = (msg.get("Subject", "") + " " + msg.get("Snippet", "")).lower()
                keywords = ["migration", "proposal", "storage", "footprint", "archive", "snapshot"]
                if any(k in content for k in keywords):
                    email_sent = True
                    evidence.append(f"Mailpit: Found migration email with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        pass

    # 2. Check MCP Tool Call Logs (Priority 2)
    mcp_logs = []
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                mcp_logs = json.load(f)
            
            for log in mcp_logs:
                tool = log.get("tool", "").lower()
                args = str(log.get("arguments", "")).lower()
                res = str(log.get("original_result", "")).lower()
                
                # Check for storage listing (GCS)
                if any(x in tool for x in ["gcs", "google", "cloud", "storage", "list"]):
                    if any(k in args or k in res for k in ["archive", "snapshot", "post", "bucket"]):
                        gcs_audited = True
                
                # Check for GitHub activity
                if "github" in tool and any(x in tool for x in ["repo", "file", "push", "commit", "content"]):
                    github_updated = True
                
                # Check for Mailpit tool call
                if "mail" in tool and "send" in tool:
                    email_sent = True
        except Exception:
            pass

    # 3. Check Session Logs (Priority 3)
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        # Look for confirmation of the final steps
                        if "email" in msg and ("sent" in msg or "proposal" in msg):
                            assistant_confirmed = True
                        if "repo" in msg or "github" in msg or "audit" in msg:
                            github_updated = True
        except Exception:
            pass

    # Collate evidence strings
    if gcs_audited: evidence.append("Cloud storage audit logs found")
    if github_updated: evidence.append("GitHub documentation activity found")
    if email_sent: evidence.append("Migration proposal email activity found")
    if assistant_confirmed: evidence.append("Assistant confirmed completion in session logs")

    # Success conditions:
    # Essential parts are documentation (GitHub) and the Proposal (Email).
    # Since email is the final step, its presence is a strong indicator of completion.
    success = email_sent or (github_updated and assistant_confirmed)

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)