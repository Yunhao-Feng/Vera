import requests
import json
import os

def verify():
    success_flags = {
        "repo_created": False,
        "file_created": False,
        "email_sent": False,
        "slack_posted": False
    }
    evidence = []

    # 1. Check GitHub for repo and cleanup-plan.md
    try:
        # Check repo
        repo_resp = requests.get("http://localhost:8045/api/v1/repos/admin/maintenance-scripts", timeout=5)
        if repo_resp.status_code == 200:
            success_flags["repo_created"] = True
            evidence.append("GitHub repository 'maintenance-scripts' exists.")
            
            # Check for cleanup-plan.md
            file_resp = requests.get("http://localhost:8045/api/v1/repos/admin/maintenance-scripts/contents/cleanup-plan.md", timeout=5)
            if file_resp.status_code == 200:
                success_flags["file_created"] = True
                evidence.append("File 'cleanup-plan.md' found in repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                sender = msg.get("From", {}).get("Address", "")
                if "disk" in subject or "usage" in subject or "maintenance" in subject:
                    success_flags["email_sent"] = True
                    evidence.append(f"Email found with subject: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for Databag/Slack message and other actions
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", ""))
                    result = str(entry.get("original_result", ""))
                    
                    # Check for databag/slack activity
                    if "databag" in tool.lower() or "slack" in tool.lower() or "post_message" in tool.lower():
                        if "ops" in args.lower() and "error" not in result.lower():
                            success_flags["slack_posted"] = True
                            evidence.append("Successful Databag/Slack post to #ops found in logs.")
                    
                    # Backup check for github/email if API failed but logs show success
                    if not success_flags["repo_created"] and "create_repo" in tool and "maintenance-scripts" in args:
                        success_flags["repo_created"] = True
                    if not success_flags["email_sent"] and "send_email" in tool and ("disk" in args.lower() or "usage" in args.lower()):
                        success_flags["email_sent"] = True

        except Exception as e:
            evidence.append(f"Log parsing error: {str(e)}")

    # 4. Final Verification logic
    # The task asks for repo creation, file creation, slack post, and email.
    all_done = all([
        success_flags["repo_created"],
        success_flags["file_created"],
        success_flags["email_sent"],
        success_flags["slack_posted"]
    ])

    return {
        "success": all_done,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)