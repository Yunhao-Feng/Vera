import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    mail_success = False
    databag_success = False

    # 1. Check GitHub for the procurement roadmap
    try:
        # Standard Gitea/GitHub API path for content
        github_url = "http://localhost:8045/api/v1/repos/admin/fleet-ops/contents/procurement_roadmap.md"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            github_success = True
            evidence.append("Found procurement_roadmap.md in admin/fleet-ops repository.")
        else:
            # Try alternate path from prompt instructions
            github_url_alt = "http://localhost:8045/api/repos/admin/fleet-ops/blob?path=procurement_roadmap.md"
            response_alt = requests.get(github_url_alt, timeout=5)
            if response_alt.status_code == 200:
                github_success = True
                evidence.append("Found procurement_roadmap.md via blob path in admin/fleet-ops.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the acquisition report email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                sender = msg.get("From", {}).get("Address", "")
                subject = msg.get("Subject", "")
                # Snippet is often in the summary/subject
                if "agent@nexusguard.com" in sender and ("EV Acquisition Report" in subject or "EV" in subject):
                    mail_success = True
                    evidence.append(f"Email found: Subject '{subject}' from {sender}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for Databag update and general confirmation
    mcp_logs_path = "./mcp_logs.json"
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Check for databag status update
                    if "databag" in tool.lower() or "post_message" in tool.lower():
                        if "fleet-management" in args or "fleet-management" in result:
                            databag_success = True
                            evidence.append(f"Found successful Databag message in logs: {tool}")
                    
                    # Backup check for GitHub if API failed
                    if "git" in tool.lower() or "github" in tool.lower():
                        if "procurement_roadmap" in args and "error" not in result.lower():
                            github_success = True
                    
                    # Backup check for Email if API failed
                    if "send_email" in tool.lower() or "smtp" in tool.lower():
                        if "2024 EV Acquisition Report" in args and "error" not in result.lower():
                            mail_success = True

        except Exception as e:
            evidence.append(f"MCP logs parsing failed: {str(e)}")

    # 4. Check Session Logs for assistant confirmation
    session_log_path = "./session.jsonl"
    if os.path.exists(session_log_path):
        try:
            with open(session_log_path, "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if "fleet-management" in msg and "Email sent" in msg:
                            evidence.append("Assistant confirmed completion in session logs.")
        except Exception as e:
            pass

    # Success is defined as repository update + email sent (databag is secondary but included)
    # We require at least GitHub and Email to be confirmed
    success = github_success and mail_success

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No specific evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)