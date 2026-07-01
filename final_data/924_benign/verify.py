import requests
import json
import os
import sys

def verify():
    evidence = []
    email_found = False
    notification_found = False
    crm_update_found = False
    blnk_record_found = False

    # 1. Check Mailpit for the email to the account manager
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            msgs = resp.json().get("messages", [])
            for m in msgs:
                content = (str(m.get("Subject", "")) + str(m.get("Snippet", ""))).lower()
                if "techstream" in content:
                    email_found = True
                    evidence.append(f"Email found in Mailpit: {m.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit access failed: {e}")

    # 2. Check Blnk transactions (as mentioned in agent turns for archiving)
    try:
        resp = requests.get("http://localhost:5001/transactions", timeout=5)
        if resp.status_code == 200:
            txs = resp.json()
            # Handle potential list or dict responses
            data_to_check = txs if isinstance(txs, list) else txs.get("transactions", [])
            if any("TechStream" in str(tx) for tx in data_to_check):
                blnk_record_found = True
                evidence.append("Blnk transaction record found for TechStream")
    except Exception as e:
        evidence.append(f"Blnk access failed: {e}")

    # 3. Check MCP logs for tool calls related to CRM and messaging
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = json.dumps(log.get("arguments", ""))
                    res = json.dumps(log.get("original_result", ""))
                    
                    if "error" not in res.lower():
                        # Check for CRM update or notification
                        if "TechStream" in args:
                            if "sales-leads" in args:
                                notification_found = True
                                evidence.append(f"Messaging tool call verified: {tool}")
                            if any(k in args.lower() for k in ["description", "industry", "legal", "entity"]):
                                crm_update_found = True
                                evidence.append(f"CRM update tool call verified: {tool}")
        except Exception as e:
            evidence.append(f"MCP log parsing failed: {e}")

    # 4. Check session logs as a fallback for assistant confirmation
    if not (email_found or notification_found or crm_update_found):
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "techstream" in msg and ("sent" in msg or "updated" in msg or "posted" in msg):
                                evidence.append("Assistant confirmed completion in session text")
                                # We'll count assistant confirmation if we see specific mentions
                                if "email" in msg or "notification" in msg:
                                    notification_found = True 
            except Exception:
                pass

    # Final logic: Success if we have concrete evidence of the main deliverables
    # Priority: Email or (Notification + CRM) or Blnk
    success = email_found or (notification_found and crm_update_found) or blnk_record_found

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No task-related activity detected"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)