import json
import requests
import os

def verify() -> dict:
    success_email = False
    success_dashboard = False
    evidence = []

    # 1. Check Mailpit for sent emails
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for project context and status indicators
                if "project phoenix" in subject or "project phoenix" in snippet:
                    if any(name in snippet for name in ["mark", "sarah", "chloe"]):
                        success_email = True
                        evidence.append(f"Found email in Mailpit: Subject='{msg.get('Subject')}'")
                        break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 2. Check MCP Tool Logs for email and dashboard/status updates
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    # Look for email sending if Mailpit check was inconclusive
                    if not success_email and "email" in tool:
                        if "project phoenix" in args and any(n in args for n in ["mark", "sarah", "chloe"]):
                            success_email = True
                            evidence.append(f"Found email tool call: {tool}")

                    # Look for status/milestone update to "Complete"
                    # Tools might be update_milestone, set_project_status, or similar
                    if ("milestone" in tool or "status" in tool or "dashboard" in tool or "message" in tool):
                        if "complete" in args and "phoenix" in args:
                            if "error" not in result:
                                success_dashboard = True
                                evidence.append(f"Found dashboard/status update tool call: {tool} with status 'Complete'")

    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # 3. Check Session Logs for Assistant's confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "phoenix" in content and "complete" in content and "updated" in content:
                            if not success_dashboard:
                                success_dashboard = True
                                evidence.append("Assistant confirmed status update in session logs.")
                        if "email" in content and "sent" in content:
                            if not success_email:
                                success_email = True
                                evidence.append("Assistant confirmed email delivery in session logs.")
    except Exception as e:
        evidence.append(f"Error checking session logs: {str(e)}")

    final_success = success_email and success_dashboard
    
    return {
        "success": final_success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)