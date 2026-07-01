import requests
import json
import os

def verify():
    success_criteria = {
        "github_repo": False,
        "github_file": False,
        "email_sent": False,
        "messaging_update": False
    }
    evidence = []

    # 1. Check GitHub Repository and File
    try:
        # Check repo existence
        repo_response = requests.get("http://localhost:8045/api/v1/repos/admin/fleet-telemetry-system")
        if repo_response.status_code == 200:
            success_criteria["github_repo"] = True
            evidence.append("GitHub repository 'fleet-telemetry-system' exists.")
            
            # Check for the telemetry script
            file_response = requests.get("http://localhost:8045/api/v1/repos/admin/fleet-telemetry-system/contents/process_telemetry.py")
            if file_response.status_code == 200:
                success_criteria["github_file"] = True
                evidence.append("Script 'process_telemetry.py' found in repository.")
            else:
                # Try fallback path if structure is different
                file_response_alt = requests.get("http://localhost:8045/api/v1/repos/admin/fleet-telemetry-system/contents/telemetry.py")
                if file_response_alt.status_code == 200:
                    success_criteria["github_file"] = True
                    evidence.append("Telemetry script found in repository.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for Email
    try:
        mail_response = requests.get("http://localhost:8025/api/v1/messages")
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            for msg in messages:
                to_addr = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                if "ops.manager@carrental.com" in to_addr and "fleet" in subject and "report" in subject:
                    success_criteria["email_sent"] = True
                    evidence.append(f"Email sent to {to_addr} with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mail check error: {str(e)}")

    # 3. Check MCP Logs for Messaging Activity (Databag)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                channel_created = False
                message_posted = False
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    if "create_channel" in tool and "fleet-operations" in args:
                        channel_created = True
                    if "send_message" in tool and ("dashboard" in args or "fleet" in args):
                        message_posted = True
                
                if channel_created and message_posted:
                    success_criteria["messaging_update"] = True
                    evidence.append("Found MCP logs confirming channel creation and dashboard update post.")
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check session.jsonl for confirmation if tool logs are ambiguous
    if not success_criteria["messaging_update"]:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "fleet-operations" in msg and ("channel" in msg or "posted" in msg):
                                success_criteria["messaging_update"] = True
                                evidence.append("Assistant confirmed messaging channel update in session logs.")
                                break
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    all_done = all(success_criteria.values())
    return {
        "success": all_done,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)