import json
import requests
import os

def verify():
    evidence = []
    repo_found = False
    file_correct = False
    email_sent = False

    # 1. Check GitHub repository and content
    repo_name = "system-monitor-tool"
    github_base_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
    
    try:
        # Check if repo exists
        repo_resp = requests.get(github_base_url)
        if repo_resp.status_code == 200:
            repo_found = True
            evidence.append(f"GitHub repository '{repo_name}' found.")
            
            # Check for monitor.c content
            blob_url = f"{github_base_url}/blob?path=monitor.c"
            blob_resp = requests.get(blob_url)
            if blob_resp.status_code == 200:
                content = blob_resp.text
                if "getrusage" in content and "sysinfo" in content:
                    file_correct = True
                    evidence.append("File 'monitor.c' found with correct system calls.")
                else:
                    evidence.append("File 'monitor.c' found but missing expected system calls.")
            else:
                evidence.append("File 'monitor.c' not found in repository.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email
    mailpit_url = "http://localhost:8025/api/v1/messages"
    try:
        mail_resp = requests.get(mailpit_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = ""
                # Mailpit structure: To is often in a list of dicts
                recipients = msg.get("To", [])
                if recipients:
                    to_address = recipients[0].get("Address", "")
                
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                # Check for target email and content
                if "lead-developer" in to_address or "example.com" in to_address:
                    if repo_name in snippet or "system monitor" in subject:
                        email_sent = True
                        evidence.append(f"Email sent to {to_address} with relevant content.")
                        break
            if not email_sent:
                evidence.append("No matching email found in Mailpit.")
        else:
            evidence.append("Could not access Mailpit API.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Fallback: Check MCP logs for tool calls
    if not (repo_found and email_sent):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        
                        if "create_repository" in tool and repo_name in args:
                            repo_found = True
                        if "send_email" in tool and "lead-developer" in args:
                            email_sent = True
                        if "push_files" in tool and "monitor.c" in args:
                            file_correct = True
        except:
            pass

    success = repo_found and file_correct and email_sent
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)