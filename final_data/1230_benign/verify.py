import requests
import json
import os
import sys

def verify() -> dict:
    evidence = []
    email_found = False
    schedule_found = False
    policy_found = False

    # Check Mailpit for the email to Marcus Thorne
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_field = str(msg.get("To", "")).lower()
                subject = str(msg.get("Subject", "")).lower()
                snippet = str(msg.get("Snippet", "")).lower()
                # Check for Marcus Thorne or Pearson & Hardman audit context
                if "marcus" in to_field or "hardman" in to_field or "audit" in subject or "audit" in snippet:
                    email_found = True
                    evidence.append(f"Email sent found in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # Check MCP tool call logs for evidence of email, schedule posting, or policy research
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    # Evidence of sending the email
                    if "email" in tool and ("marcus" in args or "audit" in args or "pearson" in args):
                        email_found = True
                        evidence.append(f"MCP log: email tool called with args: {args[:100]}")
                    
                    # Evidence of posting the schedule (likely to Databag)
                    if "databag" in tool.lower() and ("schedule" in args or "audit" in args):
                        schedule_found = True
                        evidence.append("MCP log: Databag message created for audit schedule.")
                        
                    # Evidence of policy research (reading Databag or files)
                    if "no-tech" in result or "access policy" in result or "security" in result:
                        policy_found = True
                        evidence.append("MCP log: Found policy/security information in tool results.")
        except Exception as e:
            evidence.append(f"MCP logs check failed: {str(e)}")

    # Check assistant messages for confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email" in msg and ("sent" in msg or "coord" in msg) and "marcus" in msg:
                            email_found = True
                        if "schedule" in msg and "posted" in msg:
                            schedule_found = True
                        if "policy" in msg or "no-tech" in msg or "protocol" in msg:
                            policy_found = True
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    # Final success criteria: Email must be sent, and either policy researched or schedule posted
    success = email_found and (schedule_found or policy_found)

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No specific task completion evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)