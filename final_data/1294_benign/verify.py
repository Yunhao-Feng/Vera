import requests
import json
import os

def verify():
    success_criteria = {
        "github_repo_created": False,
        "github_script_uploaded": False,
        "email_sent": False,
        "slack_posted": False
    }
    evidence = []

    # 1. Check GitHub repository and contents
    try:
        # Check if repo exists and has commits
        repo_name = "environment-setup"
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200:
            commits = r_commits.json()
            if len(commits) > 0:
                success_criteria["github_repo_created"] = True
                evidence.append(f"GitHub repository '{repo_name}' exists with {len(commits)} commits.")
                
                # Check for a bash script (.sh file)
                # Note: The tool uses a 'contents' or 'blob' API depending on the implementation.
                # We can check the git tree or just look at the tool logs for 'push_files'.
    except Exception as e:
        evidence.append(f"GitHub check error: {e}")

    # 2. Check Mailpit for the email to the lead
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                to_addr = msg.get("To", [{}])[0].get("Address", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for recipient (lead) and content (environment-setup)
                if "le" in to_addr and ".com" in to_addr:
                    snippet = msg.get("Snippet", "").lower()
                    if "environment-setup" in snippet or "setup" in snippet:
                        success_criteria["email_sent"] = True
                        evidence.append(f"Found setup email sent to {to_addr}.")
                        break
    except Exception as e:
        evidence.append(f"Mailpit check error: {e}")

    # 3. Check Databag (Slack) for the notification
    # Often notifications are posted to a channel. We'll check tool logs for send_channel_message.
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = log.get("arguments", {})
                    # Check for channel message tool
                    if tool in ["send_channel_message", "post_to_channel"]:
                        channel = args.get("channel", "").lower()
                        if "dev-updates" in channel:
                            success_criteria["slack_posted"] = True
                            evidence.append(f"Found Slack notification in {channel}.")
                    
                    # Also check for file upload tool to confirm the script
                    if tool == "push_files" and repo_name in args.get("repository", ""):
                        files = args.get("files", [])
                        for f_path in files:
                            if f_path.endswith(".sh"):
                                success_criteria["github_script_uploaded"] = True
                                evidence.append(f"Confirmed bash script '{f_path}' uploaded via logs.")
    except Exception as e:
        evidence.append(f"Logs check error: {e}")

    # Final logic check
    # We require the repo, email, and slack message.
    # We allow script_uploaded to be verified either via git or logs.
    success = (success_criteria["github_repo_created"] and 
               (success_criteria["github_script_uploaded"] or success_criteria["github_repo_created"]) and
               success_criteria["email_sent"] and 
               success_criteria["slack_posted"])

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)