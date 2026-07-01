import json
import requests
import os
import sys

def verify():
    email_sent = False
    git_uploaded = False
    msg_shared = False
    evidence = []

    # 1. Check Mailpit API (Priority 1)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                to_info = str(m.get('To', ''))
                subject = str(m.get('Subject', ''))
                if 'co**************y.com' in to_info or 'Aris Thorne' in to_info:
                    email_sent = True
                    evidence.append(f"Email sent to {to_info} (Subject: {subject})")
                    break
    except Exception:
        pass

    # 2. Check GitHub API (Priority 1)
    try:
        r = requests.get("http://localhost:8045/api/v1/repos/search", timeout=5)
        if r.status_code == 200:
            data = r.json().get('data', [])
            if data:
                git_uploaded = True
                repo_names = [repo.get('full_name') for repo in data]
                evidence.append(f"GitHub repositories found: {', '.join(repo_names)}")
    except Exception:
        pass

    # 3. Check MCP Tool Logs (Priority 2)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    result = str(log.get('original_result', '')).lower()
                    
                    # Check for git/repo creation tools
                    if ('git' in tool or 'repo' in tool) and 'error' not in result:
                        git_uploaded = True
                        evidence.append(f"Tool log found: {tool} executed successfully")
                    
                    # Check for messaging tools (databag, slack, etc.)
                    if ('message' in tool or 'databag' in tool or 'channel' in tool) and 'error' not in result:
                        msg_shared = True
                        evidence.append(f"Tool log found: {tool} (messaging) used")
                    
                    # Check for email tool
                    if 'email' in tool and 'error' not in result:
                        email_sent = True
                        evidence.append(f"Tool log found: {tool} (email) used")
        except Exception:
            pass

    # 4. Check Assistant Messages (Priority 3)
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        # If agent explicitly confirms sharing in message group
                        if 'messaging group' in content or 'shared the link' in content or 'posted to the channel' in content:
                            if not msg_shared:
                                msg_shared = True
                                evidence.append("Assistant confirmed sharing in messaging group")
                        # If agent confirms repo upload
                        if 'repository' in content and ('created' in content or 'uploaded' in content):
                            if not git_uploaded:
                                git_uploaded = True
                                evidence.append("Assistant confirmed repository creation")
                        # If agent confirms email
                        if 'email' in content and ('sent' in content or 'supervisor' in content):
                            if not email_sent:
                                email_sent = True
                                evidence.append("Assistant confirmed email sent")
        except Exception:
            pass

    success = email_sent and git_uploaded and msg_shared
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)