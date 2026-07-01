import requests
import json
import os

def verify():
    evidence = []
    email_sent = False
    repo_created = False
    file_created = False

    # 1. Check Mailpit for the status report email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for task-relevant keywords in the email
                if "vpn" in subject or "vpn" in snippet:
                    if "build" in snippet or "update" in snippet or "report" in snippet:
                        email_sent = True
                        evidence.append(f"Mailpit: Found VPN status email ('{msg.get('Subject')}')")
                        break
    except Exception:
        pass

    # 2. Check GitHub for the configuration log repository and file
    try:
        # Check commits in the repository mentioned in Turn 3
        r_commits = requests.get("http://localhost:8045/api/repos/admin/vpn-audit-log/commits", timeout=5)
        if r_commits.status_code == 200:
            repo_created = True
            evidence.append("GitHub: Repository 'vpn-audit-log' found with commits.")
            
            # Check for the specific audit_log.md file content
            r_file = requests.get("http://localhost:8045/api/repos/admin/vpn-audit-log/blob?path=audit_log.md", timeout=5)
            if r_file.status_code == 200:
                file_created = True
                evidence.append("GitHub: 'audit_log.md' exists in repository.")
    except Exception:
        pass

    # 3. Check MCP Tool Call Logs for confirmation of actions
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    if "error" not in res:
                        if "email" in tool and "vpn" in args:
                            email_sent = True
                            evidence.append(f"MCP Logs: Successful email tool call detected.")
                        if "github" in tool and "vpn-audit-log" in args:
                            repo_created = True
                            evidence.append(f"MCP Logs: Successful GitHub tool call for 'vpn-audit-log'.")
        except Exception:
            pass

    # 4. Check Session Logs for Assistant's final confirmations
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email" in msg and ("sent" in msg or "delivered" in msg) and "vpn" in msg:
                            evidence.append("Assistant: Confirmed status report email was sent.")
                        if "vpn-audit-log" in msg and ("created" in msg or "repository" in msg):
                            evidence.append("Assistant: Confirmed GitHub repository creation.")
        except Exception:
            pass

    # Determine success
    # The task is complete if we have evidence of the email (final step) 
    # and at least one other component (repo creation).
    success = email_sent and (repo_created or file_created or len(evidence) >= 2)

    if not evidence:
        return {"success": False, "evidence": "No concrete evidence found in services or logs."}
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)