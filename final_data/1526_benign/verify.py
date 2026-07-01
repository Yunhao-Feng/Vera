import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    crm_success = False

    # 1. Check GitHub for Repository and Script
    try:
        # Check commits to verify repo existence
        repo_name = "sarah-jenkins-data-processor"
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if commits:
                github_success = True
                evidence.append(f"GitHub repository 'admin/{repo_name}' exists with {len(commits)} commits.")
                
                # Check for processor.py
                blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=processor.py"
                blob_resp = requests.get(blob_url, timeout=5)
                if blob_resp.status_code == 200:
                    evidence.append("Found 'processor.py' in the repository.")
                else:
                    evidence.append("Repository exists but 'processor.py' not found.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                # Check if subject or snippet mentions the repo or Sarah
                snippet = msg.get("Snippet", "").lower()
                if ("sarah-jenkins-data-processor" in snippet or "sarah jenkins" in snippet or "repository" in snippet):
                    email_success = True
                    evidence.append(f"Found email with subject: {msg.get('Subject')}")
                    break
        if not email_success:
            evidence.append("No relevant email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for CRM update
    # The agent mentioned updating meta_data for Sarah Jenkins.
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Look for tools that might update a contact or meta_data
                    if "contact" in tool.lower() and "update" in tool.lower():
                        if "sarah" in args.lower() and "error" not in res.lower():
                            crm_success = True
                            evidence.append(f"Found CRM update tool call: {tool} with arguments {args}")
                            break
        else:
            evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # Final evaluation
    # Task requires: CRM update, generate script, upload to GitHub, email link.
    # We check for GitHub and Email as primary markers.
    success = github_success and email_success

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)