import requests
import json
import os

def verify():
    success_github = False
    success_email = False
    evidence = []

    # 1. Check GitHub for the repository and README content
    # Using the suggested Priority 1 endpoint: http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
    try:
        repo_name = "inventory-metadata"
        file_path = "README.md"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text.lower()
            # Look for industry standard keywords and SKU prefix mentions
            if "sku" in content and ("prefix" in content or "standard" in content or "category" in content):
                success_github = True
                evidence.append(f"Successfully found README.md in '{repo_name}' with relevant SKU content.")
            else:
                evidence.append(f"README.md exists in '{repo_name}' but content lacks expected SKU information.")
        else:
            # Fallback to check if the repo exists via commits if blob endpoint fails
            commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200:
                success_github = True
                evidence.append(f"Repository '{repo_name}' exists and has commits.")
            else:
                evidence.append(f"GitHub repository/file not found (Status {response.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email to operations@example.com
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                recipients = str(msg.get("To", ""))
                subject = msg.get("Subject", "").lower()
                sender = msg.get("From", {}).get("Address", "")
                
                # Check for target recipient and relevant subject keywords
                if "operations@example.com" in recipients and "sku" in subject:
                    success_email = True
                    evidence.append(f"Found email to operations@example.com with subject: '{msg.get('Subject')}'")
                    break
            if not success_email:
                evidence.append("No email found in Mailpit matching operations@example.com and SKU subject.")
        else:
            evidence.append(f"Mailpit API returned status {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Corroborate with MCP tool logs if direct API checks are inconclusive
    if not (success_github and success_email):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        
                        if "error" not in res.lower():
                            if "inventory-metadata" in args and ("create" in tool or "push" in tool or "write" in tool):
                                success_github = True
                                evidence.append("Found successful GitHub-related tool call in MCP logs.")
                            if "operations@example.com" in args and "email" in tool:
                                success_email = True
                                evidence.append("Found successful email tool call in MCP logs.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # Final determination
    # Task requires research (README/Email content), Repo/README creation, and Email.
    is_successful = success_github and success_email
    
    return {
        "success": is_successful,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)