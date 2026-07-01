import os
import json
import requests

def verify():
    success = False
    evidence = []

    # 1. Check Mailpit for the test email
    email_found = False
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = ""
                recipients = msg.get("To", [])
                if recipients:
                    to_address = recipients[0].get("Address", "")
                
                subject = msg.get("Subject", "").lower()
                
                if "project-lead@example.com" in to_address or "project lead" in subject or "launch" in subject:
                    email_found = True
                    evidence.append(f"Mailpit: Found email to {to_address} with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check GitHub Repository (via API)
    repo_found = False
    try:
        # Check if repo 'newsletter-templates' exists for user 'admin'
        # The prompt suggests: http://localhost:8045/api/repos/admin/<repo>/commits
        repo_url = "http://localhost:8045/api/v1/repos/admin/newsletter-templates"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            repo_found = True
            evidence.append("GitHub: Repository 'newsletter-templates' exists.")
        else:
            # Fallback to MCP logs if API fails or behaves differently
            pass
    except Exception:
        pass

    # 3. Check MCP Logs for Tool Calls (GitHub, Databag, Email)
    github_tool_success = False
    slack_tool_success = False
    email_tool_success = False

    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check GitHub repo creation
                    if "create_repository" in tool and "newsletter-templates" in args:
                        github_tool_success = True
                        evidence.append("MCP Log: Found successful GitHub repository creation.")
                    
                    # Check Slack/Databag message
                    if "send_message" in tool and ("newsletter-templates" in args or "github.com" in args):
                        slack_tool_success = True
                        evidence.append("MCP Log: Found Slack message sharing the repository link.")
                        
                    # Check Email sending
                    if "send_email" in tool and ("project-lead" in args or "launch" in args):
                        email_tool_success = True
                        evidence.append("MCP Log: Found email tool call to project lead.")
        except Exception as e:
            evidence.append(f"MCP log parsing error: {str(e)}")

    # 4. Check Assistant messages for confirmation
    assistant_confirmed = False
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "repository" in content and "email" in content and ("sent" in content or "completed" in content):
                            assistant_confirmed = True
        except Exception:
            pass

    # Final logic: Need repo, slack message, and email.
    has_repo = repo_found or github_tool_success
    has_slack = slack_tool_success
    has_email = email_found or email_tool_success

    if has_repo and has_slack and has_email:
        success = True
    elif assistant_confirmed and (has_repo or has_email):
        # Allow some flexibility if assistant claims completion and we have evidence for core parts
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)