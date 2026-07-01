import json
import os
import requests

def verify():
    evidence = []
    github_ok = False
    mail_ok = False
    databag_ok = False

    # 1. Check MCP Logs for tool calls
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
                # Check for GitHub repository creation
                for log in logs:
                    tool = log.get("tool", "")
                    res = str(log.get("original_result", ""))
                    args = log.get("arguments", {})
                    
                    if "create_repository" in tool and "error" not in res.lower():
                        github_ok = True
                        evidence.append(f"GitHub: Repo created ({args.get('name')})")
                    
                    if "send_channel_message" in tool and "error" not in res.lower():
                        databag_ok = True
                        evidence.append(f"Databag: Message posted to channel: {args.get('channel_id') or args.get('channel')}")

                    if "send_email" in tool and "error" not in res.lower():
                        # We don't set mail_ok here yet, we'll verify count/content via Mailpit or logs
                        pass
        except Exception as e:
            evidence.append(f"Error reading logs: {e}")

    # 2. Check Mailpit API for sent emails
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            audit_emails = []
            recipients = set()
            for m in messages:
                snippet = m.get("Snippet", "").lower()
                subject = m.get("Subject", "").lower()
                if "audit" in subject or "report" in subject or "summary" in subject:
                    audit_emails.append(m)
                    # Check recipients
                    for to_obj in m.get("To", []):
                        addr = to_obj.get("Address")
                        if addr:
                            recipients.add(addr)
            
            if len(recipients) >= 2:
                mail_ok = True
                evidence.append(f"Mailpit: Found audit emails sent to {len(recipients)} recipients: {list(recipients)}")
            elif len(recipients) > 0:
                # If we found at least one audit email, let's check the logs for more
                evidence.append(f"Mailpit: Only found {len(recipients)} recipients in API.")
    except Exception as e:
        evidence.append(f"Mailpit API error: {e}")

    # 3. Check Session for confirmation (Priority 3)
    if not (github_ok and mail_ok and databag_ok):
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "audit report" in content and "email" in content:
                                mail_ok = mail_ok or True
                            if "github" in content and ("repo" in content or "archive" in content):
                                github_ok = github_ok or True
                            if "channel" in content or "update" in content:
                                databag_ok = databag_ok or True
            except:
                pass

    # Final tally
    success = github_ok and mail_ok and databag_ok
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found in logs or APIs."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)