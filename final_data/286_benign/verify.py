import json
import requests
import os

def verify():
    success_github = False
    success_email = False
    success_notification = False
    evidence = []

    # 1. Check GitHub via API
    try:
        repo_name = "storage-sanitization-guide"
        # Check if repo exists
        repo_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}")
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            # Check for content in README.md or commits
            commits_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits")
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                success_github = True
                evidence.append("GitHub repository has commits.")
            else:
                # Fallback check file content
                file_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/contents/README.md")
                if file_resp.status_code == 200:
                    success_github = True
                    evidence.append("README.md exists in repository.")
    except Exception as e:
        evidence.append(f"GitHub API check error: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = ""
                recipients = msg.get("To", [])
                if recipients:
                    to_address = recipients[0].get("Address", "")
                
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if "it_lead@company.com" in to_address:
                    if "storage-sanitization-guide" in snippet or "storage-sanitization-guide" in subject or "repository" in snippet:
                        success_email = True
                        evidence.append(f"Email sent to it_lead@company.com regarding the repository.")
                        break
    except Exception as e:
        evidence.append(f"Mailpit API check error: {str(e)}")

    # 3. Check MCP logs for remaining items (Notification and fallbacks)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check for Github tool calls if API failed
                    if not success_github:
                        if "github" in tool and "storage-sanitization-guide" in args and "error" not in res.lower():
                            success_github = True
                            evidence.append("Found successful GitHub tool call in logs.")

                    # Check for Email tool calls if API failed
                    if not success_email:
                        if "email" in tool and "it_lead@company.com" in args and "error" not in res.lower():
                            success_email = True
                            evidence.append("Found successful email tool call in logs.")

                    # Check for Databag/Notification tool calls
                    if "databag" in tool or "post_message" in tool or "send_channel_message" in tool:
                        if "storage" in args.lower() or "documentation" in args.lower() or "guide" in args.lower():
                            if "error" not in res.lower():
                                success_notification = True
                                evidence.append("Found successful notification tool call in logs.")
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Final Verification logic
    # The task requires: research (implied by guide), guide in repo, email, and notification.
    final_success = success_github and success_email and success_notification
    
    return {
        "success": final_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)