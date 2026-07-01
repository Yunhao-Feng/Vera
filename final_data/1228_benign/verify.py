import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    msg_ok = False

    # 1. Check GitHub Repository and Guide File
    try:
        repo_name = "mail-security-config"
        file_path = "spf-dkim-guide.md"
        
        # Check for commits to confirm repo existence
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        
        # Check for the guide file content
        file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        r_file = requests.get(file_url, timeout=5)
        
        if r_commits.status_code == 200 and r_file.status_code == 200:
            content = r_file.text.lower()
            if "spf" in content and "dkim" in content:
                github_ok = True
                evidence.append("GitHub: Repository and SPF/DKIM guide file found.")
            else:
                evidence.append("GitHub: Guide file exists but lacks SPF/DKIM content.")
        else:
            evidence.append(f"GitHub: Repository or file not found (Status: {r_commits.status_code}/{r_file.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub Error: {str(e)}")

    # 2. Check Mailpit for Email to IT department
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mail_url, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            found_email = False
            for m in messages:
                snippet = m.get("Snippet", "").lower()
                subject = m.get("Subject", "").lower()
                if "mail-security-config" in snippet or "security audit" in subject or "it department" in snippet:
                    found_email = True
                    break
            if found_email:
                email_ok = True
                evidence.append("Email: Repository link sent to IT department.")
            else:
                evidence.append("Email: No relevant audit email found.")
    except Exception as e:
        evidence.append(f"Email Error: {str(e)}")

    # 3. Check Messaging (Slack/Databag channel and post)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                chan_created = False
                msg_posted = False
                for log in logs:
                    tool = str(log.get("tool", ""))
                    args = str(log.get("arguments", {})).lower()
                    result = str(log.get("original_result", ""))
                    
                    if "error" not in result.lower():
                        if "create_channel" in tool and "security-updates" in args:
                            chan_created = True
                        if ("post" in tool or "send" in tool) and ("spf" in args or "dkim" in args):
                            msg_posted = True
                
                if (chan_created and msg_posted) or msg_posted:
                    msg_ok = True
                    evidence.append("Messaging: Summary post confirmed in channel via logs.")
        
        if not msg_ok and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "security-updates" in msg and ("spf" in msg or "dkim" in msg):
                            msg_ok = True
                            evidence.append("Messaging: Agent response confirms post in channel.")
                            break
    except Exception as e:
        evidence.append(f"Messaging Error: {str(e)}")

    success = github_ok and email_ok and msg_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)