import requests
import json
import os

def verify():
    success_criteria = {
        "repo_created": False,
        "email_sent": False,
        "message_posted": False
    }
    evidence = []

    # 1. Check Gitea for Repository and File
    # Try multiple common API paths for Gitea/GitHub-like services
    repo_urls = [
        "http://localhost:8045/api/v1/repos/admin/sarah-chen-profile/contents/PROFILE.md",
        "http://localhost:8045/api/repos/admin/sarah-chen-profile/blob?path=PROFILE.md"
    ]
    
    file_found = False
    for url in repo_urls:
        try:
            resp = requests.get(url, timeout=5)
            if resp.status_code == 200:
                content = resp.text.lower()
                if "sarah chen" in content or "risk management" in content or "content" in resp.json():
                    file_found = True
                    evidence.append(f"Found PROFILE.md via {url}")
                    break
        except Exception:
            continue
    
    if file_found:
        success_criteria["repo_created"] = True
    else:
        # Fallback: Check MCP logs for file creation
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", "")).lower()
                        if "create_file" in tool and "profile.md" in args and "sarah-chen" in args:
                            success_criteria["repo_created"] = True
                            evidence.append("Found file creation in MCP logs.")
                            break
        except Exception as e:
            evidence.append(f"Error checking MCP logs for repo: {e}")

    # 2. Check Mailpit for Email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                if "department head" in subject or "sarah chen" in subject or "profile" in subject:
                    success_criteria["email_sent"] = True
                    evidence.append(f"Found email in Mailpit with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check for Databag Message (via MCP logs or Session logs)
    # Databag usually uses a 'send_message' or 'post_message' tool
    message_found = False
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    args = str(log.get("arguments", "")).lower()
                    if ("databag" in log.get("tool", "").lower() or "message" in log.get("tool", "").lower()) and \
                       ("sarah" in args or "welcome" in args or "head" in args):
                        message_found = True
                        evidence.append("Found welcome message in MCP logs.")
                        break
    except Exception:
        pass

    if not message_found:
        # Check session logs for assistant confirmation of Databag/Slack message
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg_content = data.get("message", "").lower()
                            if ("welcome message" in msg_content or "databag" in msg_content) and \
                               ("posted" in msg_content or "sent" in msg_content or "complete" in msg_content):
                                message_found = True
                                evidence.append("Found message confirmation in assistant response.")
                                break
        except Exception:
            pass

    if message_found:
        success_criteria["message_posted"] = True

    # Final Success determination
    # The task asks for repo creation, email, and messaging.
    success = all(success_criteria.values())
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)