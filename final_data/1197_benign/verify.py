import os
import json
import requests

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check MCP Logs for Tool Usage
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    error = log.get('error')
                    result = log.get('original_result')
                    
                    # Look for github tool calls
                    if 'github' in tool and result and not error:
                        github_success = True
                        evidence.append(f"Successful GitHub tool call found: {tool}")
                    
                    # Look for email tool calls
                    if ('email' in tool or 'send_mail' in tool) and result and not error:
                        email_success = True
                        evidence.append(f"Successful email tool call found: {tool}")
        except Exception as e:
            evidence.append(f"Error parsing mcp_logs.json: {str(e)}")

    # 2. Check Mailpit API for Sent Emails
    try:
        # Try Mailpit v1 API
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                to_info = msg.get('To', [])
                to_addr = " ".join([t.get('Address', '') for t in to_info])
                
                # Check for task-relevant keywords in subject or recipient
                if any(kw in subject.lower() for kw in ['optimization', 'reimbursement', 'budget', 'vendor']):
                    email_success = True
                    evidence.append(f"Found email in Mailpit: '{subject}' to {to_addr}")
    except Exception:
        pass

    # 3. Check GitHub API for Repository
    try:
        # Attempt to list repositories via Gitea search API
        repo_resp = requests.get("http://localhost:8045/api/v1/repos/search", timeout=5)
        if repo_resp.status_code == 200:
            repos = repo_resp.json().get('data', [])
            if repos:
                github_success = True
                for r in repos:
                    evidence.append(f"Found repository on GitHub: {r.get('full_name')}")
    except Exception:
        pass

    # 4. Check Session Logs for Assistant Confirmations (Fallback)
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        text = data.get('message', '').lower()
                        if 'email sent' in text:
                            email_success = True
                            evidence.append("Assistant text confirms email sent.")
                        if 'repository' in text and ('created' in text or 'committed' in text):
                            github_success = True
                            evidence.append("Assistant text confirms repository activity.")
        except Exception:
            pass

    # Task success is defined by finding evidence of the final stages (repo creation or email)
    success = github_success or email_success

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found in logs or APIs."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)