import requests
import json
import os

def verify():
    evidence = []
    repo_found = False
    email_sent = False
    found_repo_url = ""

    # 1. Check GitHub for any repository created by 'admin' that looks relevant
    try:
        # Try specific known path first
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/help-desk-docs", timeout=5)
        if repo_resp.status_code == 200:
            repo_found = True
            found_repo_url = "github.com/admin/help-desk-docs"
            evidence.append(f"GitHub repository '{found_repo_url}' found.")
        else:
            # List all repos for the user
            repos_resp = requests.get("http://localhost:8045/api/user/repos", timeout=5)
            if repos_resp.status_code == 200:
                for r in repos_resp.json():
                    if any(k in r['name'].lower() for k in ["help-desk", "network", "config", "docs"]):
                        repo_found = True
                        found_repo_url = r.get('html_url', r['name'])
                        evidence.append(f"Found relevant GitHub repository: {found_repo_url}")
                        break
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email containing the repository link
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                # Get full message content to check for the link
                msg_id = msg.get('ID')
                detail_resp = requests.get(f"http://localhost:8025/api/v1/message/{msg_id}", timeout=5)
                msg_content = ""
                if detail_resp.status_code == 200:
                    msg_content = detail_resp.text.lower()
                
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                
                # Check if subject/snippet/content relates to help desk or has a github link
                is_task_email = any(k in subject for k in ["help desk", "docs", "network", "guest access"]) or \
                               "github.com" in msg_content or "github.com" in snippet
                
                if is_task_email:
                    email_sent = True
                    evidence.append(f"Email found in Mailpit with subject: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Verify tool calls if APIs are inconclusive
    if not (repo_found or email_sent):
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get('tool', '')
                        if tool == 'create_repository' or tool == 'send_email':
                            res = str(log.get('original_result', ''))
                            if 'error' not in res.lower():
                                evidence.append(f"Found successful MCP tool call: {tool}")
                                if tool == 'create_repository': repo_found = True
                                if tool == 'send_email': email_sent = True
        except Exception:
            pass

    # Success if both core parts of the task (documentation repo + email) are evident
    success = repo_found and email_sent

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No relevant evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)