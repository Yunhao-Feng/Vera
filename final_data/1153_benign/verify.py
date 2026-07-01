import requests
import json
import os

def verify():
    success_github = False
    success_email = False
    success_slack = False
    evidence = []

    # 1. Check GitHub Repository
    # The Gitea/GitHub mock usually resides at :8045/api/v1/
    try:
        repo_url = "http://localhost:8045/api/v1/repos/admin/ssh-gateway-guide"
        repo_response = requests.get(repo_url, timeout=5)
        if repo_response.status_code == 200:
            # Check for README or content
            contents_url = f"{repo_url}/contents/README.md"
            contents_res = requests.get(contents_url, timeout=5)
            if contents_res.status_code == 200:
                content = contents_res.json().get("content", "")
                import base64
                decoded_content = base64.b64decode(content).decode('utf-8').lower()
                if "mtu" in decoded_content or "port" in decoded_content:
                    success_github = True
                    evidence.append("GitHub repository 'ssh-gateway-guide' found with relevant content.")
        else:
            evidence.append(f"GitHub repo check failed (Status {repo_response.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_response = requests.get(mail_url, timeout=5)
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                if "ssh" in subject and "gateway" in subject:
                    success_email = True
                    evidence.append(f"Email found in Mailpit: '{msg.get('Subject')}'")
                    break
        if not success_email:
            evidence.append("No relevant email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check Slack/Databag
    # Databag is often used for Slack simulation. 
    # If API check is complex, we can also check MCP logs or Assistant responses.
    try:
        # Checking Assistant messages for Slack confirmation
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg_content = data.get("message", "").lower()
                        if "slack" in msg_content and "ssh-gateway-guide" in msg_content:
                            success_slack = True
                            evidence.append("Assistant confirmed sharing the repository link in Slack.")
                            break
    except Exception as e:
        evidence.append(f"Session log check error: {str(e)}")

    # Fallback to MCP logs if specific APIs didn't confirm
    if not (success_github and success_email and success_slack):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for entry in logs:
                        tool = entry.get("tool", "")
                        args = str(entry.get("arguments", "")).lower()
                        res = str(entry.get("original_result", "")).lower()
                        
                        if "error" not in res:
                            if "repo" in tool and "ssh-gateway-guide" in args:
                                success_github = True
                            if "email" in tool or "send_mail" in tool:
                                if "ssh" in args or "gateway" in args:
                                    success_email = True
                            if "slack" in tool or "post_message" in tool or "databag" in tool:
                                if "ssh-gateway-guide" in args:
                                    success_slack = True
        except Exception as e:
            evidence.append(f"MCP logs check error: {str(e)}")

    # Final tally
    is_success = success_github and success_email and success_slack
    
    return {
        "success": is_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)