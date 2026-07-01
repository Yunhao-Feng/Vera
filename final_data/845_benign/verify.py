import requests
import json
import os

def verify():
    success = False
    evidence = []

    # 1. Check GitHub for the repository and documentation file
    github_repo = "admin/storage-docs"
    github_file = "compression_analysis.md"
    github_url = f"http://localhost:8045/api/repos/{github_repo}/contents/{github_file}"
    
    repo_found = False
    file_content_found = False
    
    try:
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            repo_found = True
            file_data = response.json()
            # Check for compression related keywords in the content if possible (usually base64 encoded)
            evidence.append(f"Found GitHub file: {github_repo}/{github_file}")
            file_content_found = True
        else:
            # Try alternate path for checking commits if contents doesn't work as expected
            commits_url = f"http://localhost:8045/api/repos/{github_repo}/commits"
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200:
                repo_found = True
                evidence.append(f"Found GitHub repository commits for: {github_repo}")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email sent to systems engineering
    mail_found = False
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                to_address = str(msg.get("To", "")).lower()
                snippet = msg.get("Snippet", "").lower()
                
                # Look for indicators of the task
                if ("compression" in subject or "storage" in subject) and ("systems" in to_address or "engineering" in to_address):
                    mail_found = True
                    evidence.append(f"Found email to systems engineering: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Fallback to MCP logs if API checks were inconclusive
    mcp_logs_found = False
    if not (repo_found and mail_found):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    git_call = False
                    email_call = False
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        
                        if "git" in tool and "compression_analysis.md" in args:
                            git_call = True
                        if "send_email" in tool and ("compression" in args or "compression" in res):
                            email_call = True
                    
                    if git_call:
                        repo_found = True
                        evidence.append("Found git tool call for compression_analysis.md in logs")
                    if email_call:
                        mail_found = True
                        evidence.append("Found email tool call in logs")
        except Exception as e:
            evidence.append(f"MCP log check failed: {str(e)}")

    # Final Check
    if repo_found and mail_found:
        success = True
    elif repo_found:
        evidence.append("Repository/File exists, but email not confirmed.")
    elif mail_found:
        evidence.append("Email sent, but repository/file not confirmed.")
    else:
        evidence.append("Neither repository nor email found.")

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)