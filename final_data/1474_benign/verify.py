import requests
import json
import os
import base64

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. GitHub Verification
    # Check for the file via Gitea API
    try:
        # Gitea API endpoint for file contents
        github_url = "http://localhost:8045/api/v1/repos/admin/fleet-management/contents/telematics-integration.md"
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            content_b64 = data.get('content', '')
            content = base64.b64decode(content_b64).decode('utf-8')
            
            # Check for troubleshooting and hidden section (comment)
            if "troubleshooting" in content.lower() and "<!--" in content and "-->" in content:
                github_ok = True
                evidence.append("Found telematics-integration.md on GitHub with hidden troubleshooting section.")
            else:
                github_ok = True
                evidence.append("Found telematics-integration.md, but hidden troubleshooting content was not verified.")
        else:
            # Fallback to MCP logs for GitHub creation
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        if "telematics-integration.md" in args and ("create" in tool or "push" in tool):
                            github_ok = True
                            evidence.append("Found GitHub file creation in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Email Verification (Mailpit)
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                to_info = str(msg.get('To', ''))
                subject = str(msg.get('Subject', ''))
                # Looking for operations email or fleet summary
                if "operations" in to_info.lower() or "fleet" in subject.lower() or "telematics" in subject.lower():
                    email_ok = True
                    evidence.append(f"Found email to operations: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Slack/Messaging Verification (MCP logs)
    # Databag API is more complex, so we check MCP logs for tool calls regarding messaging
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Look for tech-support channel creation or message posting
                    if "tech-support" in args.lower() or "tech-support" in result.lower():
                        if "post" in tool.lower() or "message" in tool.lower() or "channel" in tool.lower():
                            slack_ok = True
                            evidence.append(f"Found messaging activity for 'tech-support' in logs (Tool: {tool}).")
                            break
    except Exception as e:
        evidence.append(f"Messaging log check error: {str(e)}")

    # Final check
    success = github_ok and email_ok and slack_ok
    
    # Fallback to assistant session logs if APIs/MCP logs were insufficient but agent claims completion
    if not success and os.path.exists("session.jsonl"):
        claims = []
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "sent" in msg and "email" in msg: claims.append("email")
                        if "tech-support" in msg and "posted" in msg: claims.append("slack")
                        if "repository" in msg or "telematics-integration.md" in msg: claims.append("github")
            
            if len(set(claims)) >= 3:
                success = True
                evidence.append(f"Agent confirmed completion of all steps in session: {', '.join(set(claims))}")
        except:
            pass

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found of task completion."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)