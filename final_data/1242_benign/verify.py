import requests
import json
import os

def verify():
    success_flags = {
        "repo_created": False,
        "email_sent": False,
        "message_sent": False
    }
    evidence = []

    # 1. Check GitHub Repository and Content
    try:
        repo_url = "http://localhost:8045/api/repos/admin/swiftcheckout-infrastructure"
        repo_resp = requests.get(repo_url)
        if repo_resp.status_code == 200:
            success_flags["repo_created"] = True
            evidence.append("GitHub repository 'swiftcheckout-infrastructure' exists.")
            
            # Check for files
            contents_url = f"{repo_url}/contents"
            contents_resp = requests.get(contents_url)
            if contents_resp.status_code == 200:
                files = [f['name'] for f in contents_resp.json()]
                evidence.append(f"Found files in repo: {files}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            repo_link = "swiftcheckout-infrastructure"
            found_email = False
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                if repo_link in snippet or repo_link in subject:
                    found_email = True
                    break
            
            if found_email:
                success_flags["email_sent"] = True
                evidence.append("Email containing the repository link was found in Mailpit.")
            else:
                evidence.append("Email containing the repository link was NOT found in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP logs for the channel message
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Look for message tools and the target channel/subject
                    if "message" in tool.lower() and "site-migration-ops" in args and "error" not in res.lower():
                        success_flags["message_sent"] = True
                        evidence.append(f"Found successful MCP call to send message to 'site-migration-ops' via {tool}.")
                        break
        else:
            evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # Fallback to checking assistant messages in session.jsonl if logs/APIs are inconclusive
    if not success_flags["message_sent"]:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "sent" in msg and "site-migration-ops" in msg:
                                success_flags["message_sent"] = True
                                evidence.append("Found confirmation in assistant message for site-migration-ops communication.")
                                break
        except Exception as e:
            evidence.append(f"Error checking session.jsonl: {e}")

    # Final logic: Require repo and at least one communication (email or message) to be verified
    # Given the task requirements, ideally all 3.
    is_success = all(success_flags.values())
    
    return {
        "success": is_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)