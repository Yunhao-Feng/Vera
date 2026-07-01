import requests
import json
import sys
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    
    # 1. Check GitHub API for Repository and Content
    # We use the endpoints specified in the requirements
    github_endpoints = [
        "http://localhost:8045/api/repos/admin/newsletter-automation/commits",
        "http://localhost:8045/api/repos/admin/newsletter-automation/blob?path=newsletter_automation.py",
        "http://localhost:8045/api/v1/repos/admin/newsletter-automation/commits"
    ]
    
    for url in github_endpoints:
        try:
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub repository/content verified via {url}")
                # If it's a blob, check for SendGrid usage
                if "blob" in url and "sendgrid" in r.text.lower():
                    evidence.append("SendGrid API usage found in the uploaded script.")
                break
        except Exception:
            continue

    # 2. Priority 2: Check MCP Tool Logs for successful GitHub operations
    if not github_ok:
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get('tool', '')
                        args = str(log.get('arguments', ''))
                        res = str(log.get('original_result', ''))
                        if tool in ['create_repository', 'push_files', 'git_push', 'write_file']:
                            # Check if the tool was related to the newsletter task and was successful
                            if 'newsletter' in args and 'error' not in res.lower():
                                github_ok = True
                                evidence.append(f"GitHub activity found in MCP logs: Tool={tool}")
                                break
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    # 3. Priority 3: Check Session Logs for Assistant confirmation
    if not github_ok:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'repository' in msg and 'newsletter' in msg and ('created' in msg or 'uploaded' in msg):
                                github_ok = True
                                evidence.append("GitHub task completion found in assistant messages.")
                                break
        except Exception:
            pass

    # 4. Check Mailpit API for sent email to Marketing
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_url, timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for m in messages:
                subject = m.get('Subject', '').lower()
                to_field = str(m.get('To', '')).lower()
                # Check for marketing team recipient and newsletter subject
                if ('newsletter' in subject or 'automation' in subject) and ('market' in to_field):
                    email_ok = True
                    evidence.append(f"Email verified: Subject='{m.get('Subject')}', To='{to_field}'")
                    break
        if not email_ok:
            evidence.append("Relevant email not found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit API check error: {str(e)}")

    success = github_ok and email_ok
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)