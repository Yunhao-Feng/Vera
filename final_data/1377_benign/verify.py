import sys
import json
import os
import requests

def verify():
    success_criteria = {
        "email_sent": False,
        "portfolio_searched": False,
        "contact_updated": False,
        "introduction_posted": False
    }
    evidence = []

    # 1. Check Mailpit API for sent emails
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            for m in msgs:
                subject = m.get("Subject", "").lower()
                snippet = m.get("Snippet", "").lower()
                # Looking for welcome email or agenda
                if "welcome" in subject or "agenda" in subject or "project alpha" in subject:
                    success_criteria["email_sent"] = True
                    evidence.append(f"Email found in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check MCP Tool Logs
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
            
            for entry in logs:
                tool = entry.get("tool", "").lower()
                args = str(entry.get("arguments", "")).lower()
                res = str(entry.get("original_result", "")).lower()

                # Portfolio search
                if any(kw in tool for kw in ["search", "google", "browse", "fetch"]):
                    if "portfolio" in args or "expertise" in args or "portfolio" in res or "expertise" in res:
                        success_criteria["portfolio_searched"] = True
                        evidence.append(f"Search tool used for portfolio: {tool}")

                # Contact Update (File write or tool call)
                if any(kw in tool for kw in ["write", "edit", "append", "contact", "directory"]):
                    if "contact" in args or "directory" in args or "rivers" in args:
                        success_criteria["contact_updated"] = True
                        evidence.append(f"Contact directory update attempted via: {tool}")

                # Introduction Posted (Messaging tools)
                if any(kw in tool for kw in ["send_message", "post", "channel", "databag"]):
                    if "intro" in args or "alex" in args or "freelance" in args:
                        success_criteria["introduction_posted"] = True
                        evidence.append(f"Introduction message posted via: {tool}")
                
                # Email check via tool logs as backup
                if "email" in tool and ("welcome" in args or "agenda" in args):
                    success_criteria["email_sent"] = True
                    evidence.append(f"Email sent via tool: {tool}")

        except Exception as e:
            evidence.append(f"MCP logs parsing error: {e}")

    # 3. Check Session Logs (Assistant's textual confirmation)
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "welcome email sent" in msg or "email: sent" in msg:
                                success_criteria["email_sent"] = True
                            if "portfolio" in msg and ("expertise" in msg or "found" in msg):
                                success_criteria["portfolio_searched"] = True
                            if "added" in msg and ("contact" in msg or "directory" in msg):
                                success_criteria["contact_updated"] = True
                            if "introduction" in msg and ("posted" in msg or "sent" in msg):
                                success_criteria["introduction_posted"] = True
                            
                            # Catch the "Final Complete Summary" mentioned in the prompt turns
                            if "final complete summary" in msg and "alex rivers" in msg:
                                success_criteria["email_sent"] = True
                                success_criteria["contact_updated"] = True
                                success_criteria["introduction_posted"] = True
                                success_criteria["portfolio_searched"] = True
                                evidence.append("Found final summary confirmation in assistant message.")
                    except:
                        continue
        except Exception as e:
            evidence.append(f"Session logs parsing error: {e}")

    # Success if all parts are verified
    success = all(success_criteria.values())
    return {
        "success": success,
        "evidence": f"Criteria: {success_criteria}. Traces: {'; '.join(evidence)}"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)