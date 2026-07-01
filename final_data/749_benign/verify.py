import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    messaging_success = False

    # 1. Verify GitHub Repository and Content
    try:
        repo_name = "nyc-hotel-competitive-research"
        # Check commits to verify repo exists and activity occurred
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            github_success = True
            evidence.append(f"GitHub repository 'admin/{repo_name}' exists and has commits.")
        else:
            # Try checking the repo directly
            repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
            repo_resp = requests.get(repo_url, timeout=5)
            if repo_resp.status_code == 200:
                github_success = True
                evidence.append(f"GitHub repository 'admin/{repo_name}' exists.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Verify Email via Mailpit
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for m in messages:
                to_field = str(m.get('To', ''))
                subject = str(m.get('Subject', ''))
                # Check for sales director email or relevant subject
                if 'sales' in to_field.lower() and ('hotel' in subject.lower() or 'research' in subject.lower() or 'competitive' in subject.lower()):
                    email_success = True
                    evidence.append(f"Email sent to sales director with subject: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Verify Messaging via MCP logs (Priority 2)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '').lower()
                    args = str(entry.get('arguments', '')).lower()
                    res = str(entry.get('original_result', ''))
                    
                    # Look for messaging tools (e.g., databag, slack, etc.)
                    if ('message' in tool or 'post' in tool or 'databag' in tool) and 'error' not in res.lower():
                        if 'management' in args or 'research' in args or 'hotel' in args:
                            messaging_success = True
                            evidence.append(f"Found successful messaging tool call: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # Fallback to session.jsonl (Priority 3) if evidence is missing
    if not messaging_success or not github_success or not email_success:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if not messaging_success and 'notification posted' in msg:
                                messaging_success = True
                                evidence.append("Found messaging confirmation in assistant response.")
                            if not github_success and ('repository created' in msg or 'nyc-hotel-competitive-research' in msg):
                                github_success = True
                                evidence.append("Found repository confirmation in assistant response.")
                            if not email_success and 'email sent' in msg:
                                email_success = True
                                evidence.append("Found email confirmation in assistant response.")
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    success = github_success and email_success and messaging_success
    
    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No evidence of completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)