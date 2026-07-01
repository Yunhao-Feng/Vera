import requests
import json
import os

def verify():
    evidence = []
    repo_found = False
    email_found = False
    notification_found = False

    # 1. Check GitHub Repository
    try:
        r = requests.get("http://localhost:8045/api/repos/admin/newsletter-template", timeout=5)
        if r.status_code == 200:
            repo_found = True
            evidence.append("GitHub repository 'admin/newsletter-template' exists.")
            
            # Check for template file
            r_files = requests.get("http://localhost:8045/api/repos/admin/newsletter-template/contents", timeout=5)
            if r_files.status_code == 200:
                files = [f.get('name') for f in r_files.json()]
                if 'template.html' in files:
                    evidence.append("Found 'template.html' in repository.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                # Check for project status or phoenix related content
                if any(k in (subject + snippet) for k in ["Phoenix", "Sprint", "newsletter", "Status"]):
                    email_found = True
                    evidence.append(f"Email found in Mailpit: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for tool calls (Email or Messaging)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    # Verify email if API check missed it
                    if 'email' in tool and 'send' in tool:
                        if not email_found and ("Phoenix" in args or "Sprint" in args):
                            email_found = True
                            evidence.append("Found email sending tool call in MCP logs.")
                    
                    # Verify developer notification
                    if any(kw in tool for kw in ['message', 'post', 'notify', 'slack', 'databag']):
                        if 'newsletter-template' in args or 'newsletter-template' in res:
                            notification_found = True
                            evidence.append(f"Found notification tool call ({tool}) in MCP logs.")
        except Exception as e:
            evidence.append(f"Logs check error: {str(e)}")

    # 4. Check Session for Assistant Confirmation
    if not (email_found and notification_found) and os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '')
                        if "Email sent" in content and ("notification" in content.lower() or "posted" in content.lower()):
                            if not email_found: email_found = True
                            if not notification_found: notification_found = True
                            evidence.append("Assistant confirmed email and notification in session logs.")
        except:
            pass

    success = repo_found and email_found and notification_found
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)