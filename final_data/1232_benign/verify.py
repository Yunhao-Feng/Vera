import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # Check GitHub for the SQL schema file
    try:
        # Check if the file exists in the repository
        # Priority 1 Strategy: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
        repo = "demo-repo"
        filename = "inventory_setup.sql"
        github_url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path={filename}"
        
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text
            if "CREATE TABLE" in content or "inventory" in content.lower():
                github_success = True
                evidence.append(f"Found SQL schema file '{filename}' in repository '{repo}'.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # Check Mailpit for the summary email
    try:
        # Priority 1 Strategy: GET http://localhost:8025/api/v1/messages
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                # Check for keywords related to the task
                if any(kw in subject or kw in snippet for kw in ["sql", "inventory", "optimization", "setup", "database"]):
                    email_success = True
                    evidence.append(f"Found summary email with subject: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # Fallback: Check MCP logs if APIs failed
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        
                        if tool == "create_file" or tool == "push_files":
                            if "inventory_setup.sql" in args:
                                github_success = True
                                evidence.append("Found MCP log for file creation/push.")
                        
                        if "send_email" in tool or "smtp" in tool:
                            if any(kw in args.lower() for kw in ["sql", "inventory", "setup"]):
                                email_success = True
                                evidence.append("Found MCP log for sending summary email.")
        except Exception as e:
            evidence.append(f"Error checking MCP logs: {str(e)}")

    success = github_success and email_success
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)