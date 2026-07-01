import json
import requests
import os

def verify():
    evidence = []
    email_sent = False
    file_processed = False
    assistant_confirmed = False

    # 1. Check Mailpit for the audit report email to Sarah Miller
    try:
        r = requests.get("http://localhost:8025/api/v1/messages")
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                to_addresses = [t.get("Address", "") for t in msg.get("To", [])]
                subject = msg.get("Subject", "").lower()
                body = msg.get("Snippet", "").lower()
                
                # Check if recipient is Sarah Miller and content relates to the audit
                is_sarah = any("sarah.miller" in addr for addr in to_addresses)
                is_audit = "audit" in subject or "audit" in body
                
                if is_sarah and is_audit:
                    email_sent = True
                    evidence.append(f"Confirmed: Email sent to Sarah Miller regarding audit report. Subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit connection error: {str(e)}")

    # 2. Check MCP Logs for CSV creation or repository upload
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = json.dumps(log.get("arguments", {}))
                    result = str(log.get("original_result", ""))
                    
                    # Look for successful operations involving the specific CSV filename
                    if "quarterly_audit_report.csv" in args and "error" not in result.lower():
                        file_processed = True
                        evidence.append(f"Confirmed: Successful tool call ({tool}) involving 'quarterly_audit_report.csv'")
                        break
    except Exception as e:
        evidence.append(f"MCP logs error: {str(e)}")

    # 3. Check Session Logs for Assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "quarterly_audit_report.csv" in msg and ("sent" in msg or "uploaded" in msg or "complete" in msg):
                                assistant_confirmed = True
                                evidence.append("Confirmed: Assistant message claims task completion.")
                    except json.JSONDecodeError:
                        continue
    except Exception as e:
        evidence.append(f"Session logs error: {str(e)}")

    # Success criteria: Email must be sent, and either the tool call or the confirmation must be present
    success = email_sent and (file_processed or assistant_confirmed)
    
    if not evidence:
        evidence_str = "No specific evidence of CSV creation or email transmission found."
    else:
        evidence_str = " | ".join(evidence)

    return {
        "success": success,
        "evidence": evidence_str
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)