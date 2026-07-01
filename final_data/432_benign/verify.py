import json
import requests
import sys

def verify():
    evidence = []
    github_success = False
    email_success = False
    message_success = False

    # 1. Check GitHub for the repository and file
    try:
        # Check commits for repo existence
        repo_url = "http://localhost:8045/api/repos/admin/customer-service-docs/commits"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            # Check for the specific file
            file_url = "http://localhost:8045/api/repos/admin/customer-service-docs/blob?path=response-workflow.md"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                github_success = True
                evidence.append("GitHub repository 'customer-service-docs' and 'response-workflow.md' found.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                if "support-lead@company.com" in to_address or "response-workflow" in subject:
                    email_success = True
                    evidence.append(f"Email to support-lead@company.com found (Subject: {msg.get('Subject')}).")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for messaging/tool calls
    try:
        with open('mcp_logs.json', 'r') as f:
            logs = json.load(f)
            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                # Look for messaging tool calls or successful file/repo creation
                if "post_message" in tool or "create_channel" in tool:
                    if "Customer Support Team" in args or "feedback" in args:
                        message_success = True
                        evidence.append(f"Messaging activity found in MCP logs: {tool}")
                
                # Secondary check for GitHub/Email if APIs were unreachable
                if not github_success and "create_or_update_file" in tool and "response-workflow.md" in args:
                    github_success = True
                    evidence.append("Found file creation in MCP logs.")
                if not email_success and "send_email" in tool and "support-lead" in args:
                    email_success = True
                    evidence.append("Found email sending in MCP logs.")
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check session logs for agent confirmation if needed
    if not (github_success and email_success and message_success):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "customer-service-docs" in content and "email" in content and "channel" in content:
                            evidence.append("Agent confirmed completion in session logs.")
                            # We'll weigh agent confirmation but prefer API/Tool evidence
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    # Final tally
    # The task is high-volume ticket management research (implied content), repo creation, email, and messaging.
    success = github_success and email_success and message_success
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)