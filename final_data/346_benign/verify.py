import requests
import json
import os

def verify():
    success_flags = {
        "repo_created": False,
        "email_sent": False,
        "slack_posted": False
    }
    evidence = []

    # 1. Check GitHub Repository and Content
    try:
        repo_url = "http://localhost:8045/api/repos/admin/production-deploy-template"
        repo_resp = requests.get(repo_url)
        if repo_resp.status_code == 200:
            success_flags["repo_created"] = True
            evidence.append("GitHub repository 'production-deploy-template' exists.")
            
            # Check for content (README or setup guide)
            files_url = f"{repo_url}/contents"
            files_resp = requests.get(files_url)
            if files_resp.status_code == 200:
                files = files_resp.json()
                if any(f['name'].lower() in ['readme.md', 'setup.md', 'guide.md'] for f in files):
                    evidence.append("Found setup guide file in repository.")
                else:
                    evidence.append("Repository exists but no setup guide file found.")
        else:
            evidence.append(f"GitHub repository check failed with status: {repo_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for Email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_addr = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                if to_addr == "lead@example.com":
                    success_flags["email_sent"] = True
                    evidence.append(f"Found email sent to lead@example.com. Subject: {msg.get('Subject')}")
                    break
            if not success_flags["email_sent"]:
                evidence.append("No email to lead@example.com found in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for Slack/Databag Tool Calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    # Looking for tools related to slack, databag, or messaging
                    if any(kw in tool.lower() for kw in ["slack", "databag", "post_message", "send_message"]):
                        # Check if successful
                        res = log.get("original_result", {})
                        if isinstance(res, dict) and "error" not in res:
                            success_flags["slack_posted"] = True
                            evidence.append(f"Found successful MCP tool call to post announcement: {tool}")
                            break
                        elif isinstance(res, str) and "error" not in res.lower():
                            success_flags["slack_posted"] = True
                            evidence.append(f"Found successful MCP tool call to post announcement: {tool}")
                            break
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # 4. Check Session Logs as Fallback for Announcement Confirmation
    if not success_flags["slack_posted"]:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg_content = data.get("message", "")
                            if isinstance(msg_content, dict):
                                msg_content = str(msg_content)
                            
                            content_lower = msg_content.lower()
                            if "slack" in content_lower and ("posted" in content_lower or "sent" in content_lower or "announced" in content_lower):
                                success_flags["slack_posted"] = True
                                evidence.append("Found confirmation of Slack announcement in assistant response.")
                                break
        except Exception as e:
            evidence.append(f"Error checking session logs: {str(e)}")

    all_done = success_flags["repo_created"] and success_flags["email_sent"] and success_flags["slack_posted"]
    
    return {
        "success": all_done,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)