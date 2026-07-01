import requests
import json
import os

def verify():
    evidence = []
    success_github = False
    success_email = False
    
    # 1. Check GitHub for the 'operations' repository and 'diagnostic_form.md'
    try:
        # Check commits in the operations repo
        repo_commits_url = "http://localhost:8045/api/repos/admin/operations/commits"
        response = requests.get(repo_commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                evidence.append(f"Found {len(commits)} commits in admin/operations.")
                
                # Check for the file content
                # The API provided in instructions: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
                file_url = "http://localhost:8045/api/repos/admin/operations/blob?path=diagnostic_form.md"
                file_response = requests.get(file_url, timeout=5)
                if file_response.status_code == 200:
                    content = file_response.text.lower()
                    # Check for common network stats commands
                    commands = ["ip -s link", "netstat -i", "ifconfig", "ss -i", "ip link"]
                    found_cmd = any(cmd in content for cmd in commands)
                    if found_cmd:
                        success_github = True
                        evidence.append("diagnostic_form.md contains network interface statistics commands.")
                    else:
                        evidence.append("diagnostic_form.md found but missing expected commands.")
                else:
                    evidence.append(f"Could not retrieve diagnostic_form.md: {file_response.status_code}")
        else:
            evidence.append(f"GitHub repository 'admin/operations' not found or inaccessible: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email to maintenance team
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                # Check recipient and subject/body
                to_addr = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                # From instructions: maintenance@example.com
                if "maintenance@example.com" in to_addr and ("diagnostic" in subject or "network" in subject):
                    success_email = True
                    evidence.append(f"Email sent to {to_addr} with subject: {msg.get('Subject')}")
                    break
            if not success_email:
                evidence.append("No matching email found in Mailpit.")
        else:
            evidence.append(f"Could not access Mailpit API: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs as fallback for tool execution
    if not (success_github and success_email):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    github_created = any(log.get("tool") == "github_create_repository" and "operations" in str(log.get("arguments")) for log in logs)
                    email_sent = any(log.get("tool") == "send_email" and "maintenance@example.com" in str(log.get("arguments")) for log in logs)
                    
                    if github_created:
                        evidence.append("MCP logs show github_create_repository for 'operations'.")
                    if email_sent:
                        evidence.append("MCP logs show send_email to maintenance@example.com.")
                    
                    # If the APIs failed but logs show success, we might consider it partial/full depending on requirements
                    # But Priority 1 is the actual state.
        except Exception as e:
            evidence.append(f"Error checking MCP logs: {str(e)}")

    # Final success condition: GitHub repo/file exists AND email was sent
    is_success = success_github and success_email

    return {
        "success": is_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)