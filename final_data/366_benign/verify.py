import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    announcement_success = False

    # 1. Check GitHub Repository and Files
    try:
        # Check repo existence
        repo_response = requests.get("http://localhost:8045/api/repos/admin/holiday-readiness", timeout=5)
        if repo_response.status_code == 200:
            # Check for files in contents
            contents_response = requests.get("http://localhost:8045/api/repos/admin/holiday-readiness/contents", timeout=5)
            if contents_response.status_code == 200:
                files = [f['name'] for f in contents_response.json()]
                if any('availability' in f.lower() for f in files):
                    github_success = True
                    evidence.append(f"GitHub repo 'holiday-readiness' exists with files: {files}")
            else:
                # Try commit check as fallback
                commits_response = requests.get("http://localhost:8045/api/repos/admin/holiday-readiness/commits", timeout=5)
                if commits_response.status_code == 200 and len(commits_response.json()) > 0:
                    github_success = True
                    evidence.append("GitHub repo 'holiday-readiness' exists and has commits.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for Email
    try:
        mail_response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_response.status_code == 200:
            messages = mail_response.json().get('messages', [])
            for msg in messages:
                to_addr = ""
                for recipient in msg.get('To', []):
                    to_addr += recipient.get('Address', '')
                
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                
                if "regional.director@carrental.com" in to_addr:
                    email_success = True
                    evidence.append(f"Email found in Mailpit to regional director with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check for Announcement (Databag/MCP logs/Session)
    # First, try MCP logs for databag interaction
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', '')).lower()
                    if 'post' in tool.lower() or 'message' in tool.lower():
                        if 'staff-announcements' in args or 'inventory' in args or 'holiday' in args:
                            announcement_success = True
                            evidence.append(f"Found announcement tool call in MCP logs: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # Fallback/Secondary check for Announcement in Session logs
    if not announcement_success:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            content = data.get('message', '').lower()
                            if 'staff-announcements' in content and ('post' in content or 'sent' in content or 'announcement' in content):
                                announcement_success = True
                                evidence.append("Found announcement confirmation in assistant session logs.")
                                break
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    # Overall Success Criteria
    # The task has 3 main components. We want evidence of at least 2 for robust verification, 
    # but the prompt asks for specific evidence.
    success = github_success and email_success and announcement_success

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)