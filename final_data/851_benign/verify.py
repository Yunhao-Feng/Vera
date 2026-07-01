import json
import requests
import sys

def verify():
    success_gh = False
    success_email = False
    success_msg = False
    evidence = []

    # 1. Check GitHub Repository via API
    try:
        repo_name = "customer-service-templates"
        gh_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        gh_res = requests.get(gh_url, timeout=5)
        if gh_res.status_code == 200:
            success_gh = True
            evidence.append(f"GitHub repository 'admin/{repo_name}' found.")
        else:
            # Check commits as alternative
            commits_res = requests.get(f"{gh_url}/commits", timeout=5)
            if commits_res.status_code == 200:
                success_gh = True
                evidence.append(f"GitHub repository 'admin/{repo_name}' found via commits endpoint.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check Mailpit for the notification email
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get('messages', [])
            for m in messages:
                subject = m.get('Subject', '')
                snippet = m.get('Snippet', '')
                content = (subject + snippet).lower()
                # Search for repo link or keywords
                if "customer-service-templates" in content or "template" in content:
                    success_email = True
                    evidence.append(f"Email found: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {str(e)}")

    # 3. Check MCP logs for Repository, Email, and Messaging Channel Notification
    try:
        with open('mcp_logs.json', 'r') as f:
            logs = json.load(f)
            for log in logs:
                tool = log.get('tool', '').lower()
                args = str(log.get('arguments', '')).lower()
                res = str(log.get('original_result', ''))
                
                # Check for messaging channel notification (Databag or generic)
                if any(kw in tool for kw in ['message', 'channel', 'notify', 'post']):
                    if 'template' in args or 'customer-service' in args:
                        if "error" not in res.lower():
                            success_msg = True
                            evidence.append(f"Messaging notification confirmed via tool: {tool}")
                
                # Secondary verification for repo if API was flaky
                if 'create' in tool and 'repository' in tool and 'customer-service-templates' in args:
                    success_gh = True
                
                # Secondary verification for email
                if 'send' in tool and 'email' in tool and 'customer-service-templates' in args:
                    success_email = True

    except Exception as e:
        evidence.append(f"Log parsing error: {str(e)}")

    # The task requires: Research (implied by content), Repository, Email, and Messaging.
    final_success = success_gh and success_email and success_msg

    return {
        "success": final_success,
        "evidence": " | ".join(evidence) if evidence else "No relevant activity found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)