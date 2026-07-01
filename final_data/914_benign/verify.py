import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub Repository and File
    try:
        repo_name = "fleet-ops"
        repo_owner = "admin"
        file_path = "system-integration-guide.md"
        
        # Check if repo exists
        repo_url = f"http://localhost:8045/api/repos/{repo_owner}/{repo_name}"
        repo_resp = requests.get(repo_url)
        
        if repo_resp.status_code == 200:
            evidence.append(f"Repository '{repo_owner}/{repo_name}' found.")
            
            # Check for the specific file and content
            blob_url = f"http://localhost:8045/api/repos/{repo_owner}/{repo_name}/blob?path={file_path}"
            blob_resp = requests.get(blob_url)
            
            if blob_resp.status_code == 200:
                content = blob_resp.text.lower()
                # Check for standard formatting keywords
                if any(kw in content for kw in ["json", "xml", "mqtt", "protocol", "api", "fleet"]):
                    github_success = True
                    evidence.append(f"File '{file_path}' exists with relevant data formatting content.")
                else:
                    evidence.append(f"File '{file_path}' exists but lacks expected technical content.")
            else:
                evidence.append(f"File '{file_path}' not found in repository.")
        else:
            evidence.append(f"Repository '{repo_owner}/{repo_name}' not found.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                
                # Check for IT admin recipient or relevant keywords in subject/body
                to_address = ""
                if msg.get("To"):
                    to_address = "".join([t.get("Address", "") for t in msg["To"]]).lower()
                
                is_it_admin = "it" in to_address or "admin" in to_address
                has_fleet_info = "fleet" in snippet or "fleet" in subject or "integration" in snippet
                has_link = "http" in snippet or "github" in snippet or "repo" in snippet
                
                if is_it_admin and has_fleet_info and has_link:
                    email_success = True
                    evidence.append(f"Email sent to IT Admin found: '{subject}'")
                    break
            if not email_success:
                evidence.append("No matching email found in Mailpit.")
        else:
            evidence.append("Could not connect to Mailpit API.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Fallback: Check MCP Logs if APIs failed
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        
                        if tool == "create_repository" and "fleet-ops" in args:
                            evidence.append("MCP Log: Found repository creation call.")
                        if tool == "push_file" and "system-integration-guide.md" in args:
                            github_success = True
                            evidence.append("MCP Log: Found file push call.")
                        if tool == "send_email" and ("it" in args or "admin" in args):
                            email_success = True
                            evidence.append("MCP Log: Found email sending call.")
        except Exception as e:
            evidence.append(f"Error checking MCP logs: {str(e)}")

    success = github_success and email_success
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)