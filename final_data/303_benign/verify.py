import requests
import json
import os

def verify():
    evidence = []
    email_sent = False
    repo_created = False
    repo_has_content = False

    # 1. Check Mailpit for the email to the lead developer
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_addr = ""
                # Mailpit API message structure varies, checking common fields
                recipients = msg.get("To", [])
                if recipients:
                    to_addr = recipients[0].get("Address", "")
                
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "").lower()
                
                if "lead.dev@nexusguard.com" in to_addr or "lead.dev@nexusguard.com" in str(msg):
                    if "github.com" in snippet or "repo" in snippet or "service-integration" in snippet:
                        email_sent = True
                        evidence.append(f"Email found in Mailpit to {to_addr} regarding repository.")
                        break
        else:
            evidence.append(f"Mailpit API returned status {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 2. Check GitHub for the repository and content
    repo_name = "service-integration-hub"
    try:
        # Check commits to see if repo exists and has activity
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200:
            commits = r_commits.json()
            if len(commits) > 0:
                repo_created = True
                evidence.append(f"GitHub repository '{repo_name}' exists with {len(commits)} commits.")
                
                # Check for a setup guide (README.md or SETUP.md)
                for filename in ["README.md", "SETUP.md", "setup.md"]:
                    blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={filename}"
                    r_blob = requests.get(blob_url, timeout=5)
                    if r_blob.status_code == 200:
                        repo_has_content = True
                        evidence.append(f"Found setup guide: {filename}")
                        break
        else:
            evidence.append(f"GitHub repo check failed with status {r_commits.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 3. Check MCP Tool Logs for successful execution (Fallback/Supplementary)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                email_tool_called = any(
                    log.get("tool") == "send_email" and "lead.dev@nexusguard.com" in str(log.get("arguments"))
                    for log in logs
                )
                repo_tool_called = any(
                    log.get("tool") in ["create_repository", "push_files"] and "service-integration" in str(log.get("arguments"))
                    for log in logs
                )
                if email_tool_called:
                    evidence.append("MCP logs show successful email tool call.")
                if repo_tool_called:
                    evidence.append("MCP logs show successful repository creation tool call.")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {e}")

    # 4. Final verification logic
    # Success requires the repo to exist and the email to be sent.
    success = email_sent and repo_created
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)