import requests
import json
import os

def verify() -> dict:
    success_github = False
    success_email = False
    success_messaging = False
    evidence = []

    # 1. Verify GitHub Repository and File
    try:
        # Check commits to ensure repo exists
        repo_response = requests.get("http://localhost:8045/api/repos/admin/calendar-sync/commits")
        if repo_response.status_code == 200:
            # Check for the specific file
            file_response = requests.get("http://localhost:8045/api/repos/admin/calendar-sync/blob?path=sync_service.py")
            if file_response.status_code == 200:
                success_github = True
                evidence.append("GitHub repository 'calendar-sync' and file 'sync_service.py' found.")
            else:
                evidence.append("GitHub repository exists but 'sync_service.py' was not found.")
        else:
            evidence.append(f"GitHub repository 'calendar-sync' not found (Status: {repo_response.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Verify Email to IT Administrator
    try:
        mail_response = requests.get("http://localhost:8025/api/v1/messages")
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            found_email = False
            for msg in messages:
                to_address = ""
                # Check To field in the summary
                to_list = msg.get("To", [])
                if to_list:
                    to_address = to_list[0].get("Address", "").lower()
                
                subject = msg.get("Subject", "").lower()
                
                # Look for IT admin email pattern and deployment keywords
                if "coadmin" in to_address and ("deployment" in subject or "sync" in subject):
                    found_email = True
                    break
            
            if found_email:
                success_email = True
                evidence.append("Deployment summary email to IT administrator found in Mailpit.")
            else:
                evidence.append("Deployment summary email to IT administrator not found.")
        else:
            evidence.append("Could not access Mailpit API.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Verify Engineering Notification (MCP Logs)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                found_msg = False
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = entry.get("arguments", {})
                    # Look for messaging tools like send_channel_message or similar
                    if "message" in tool or "notify" in tool:
                        content = str(args).lower()
                        if "engineering" in content or "sync" in content:
                            found_msg = True
                            break
                
                if found_msg:
                    success_messaging = True
                    evidence.append("Engineering notification verified via MCP tool logs.")
                else:
                    evidence.append("No matching engineering notification found in MCP logs.")
        else:
            evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # Final tally
    final_success = success_github and success_email and success_messaging
    return {
        "success": final_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)