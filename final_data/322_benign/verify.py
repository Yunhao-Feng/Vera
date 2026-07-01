import requests
import json
import os

def verify():
    success_github = False
    success_email = False
    success_messaging = False
    evidence = []

    # 1. Check GitHub for the script and its content
    try:
        repo_name = "service-monitor-ops"
        file_path = "monitor_services.ps1"
        github_api_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        
        response = requests.get(github_api_url, timeout=5)
        if response.status_code == 200:
            content = response.text
            if "Get-Service" in content and "New-Item" in content:
                success_github = True
                evidence.append(f"Found {file_path} in repository {repo_name} with required PowerShell commands.")
            else:
                evidence.append(f"Found {file_path} but it lacked required commands (Get-Service/New-Item).")
        else:
            evidence.append(f"Could not find {file_path} in repository {repo_name} (Status: {response.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email sent to the infrastructure lead
    try:
        mail_api_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_api_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            found_email = False
            for msg in messages:
                recipients = str(msg.get("To", ""))
                snippet = str(msg.get("Snippet", ""))
                subject = str(msg.get("Subject", ""))
                if "infra-lead@company.com" in recipients and ("service-monitor-ops" in snippet or "service-monitor-ops" in subject):
                    found_email = True
                    break
            
            if found_email:
                success_email = True
                evidence.append("Found email sent to infra-lead@company.com containing the repository link.")
            else:
                evidence.append("Could not find the specific email to infra-lead@company.com in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP logs for messaging platform update
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            messaging_found = False
            for entry in logs:
                tool = entry.get("tool", "")
                args = str(entry.get("arguments", ""))
                # Look for calls to messaging tools like 'post_message' or 'send_update'
                if any(kw in tool.lower() for kw in ["message", "chat", "slack", "databag", "post"]):
                    if "infrastructure-updates" in args or "service-monitor-ops" in args:
                        messaging_found = True
                        break
            
            if messaging_found:
                success_messaging = True
                evidence.append("Found MCP log entry for messaging platform update in 'infrastructure-updates'.")
            else:
                evidence.append("Could not find relevant messaging activity in MCP logs.")
        else:
            evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # Final validation - GitHub script and Email are the core components
    # Messaging is also required but sometimes implemented via different tool names.
    # We'll consider it successful if GitHub and Email criteria are met, as they are specific.
    overall_success = success_github and success_email and success_messaging

    return {
        "success": overall_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)