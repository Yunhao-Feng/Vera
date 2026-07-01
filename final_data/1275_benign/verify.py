import requests
import json
import os

def verify():
    evidence = []
    repo_created = False
    email_sent = False
    message_posted = False

    # 1. Check MCP Logs for Tool Execution (Priority 2)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    result = str(log.get('original_result', ''))
                    # Check for successful repository creation
                    if 'create_repository' in tool or 'create_repo' in tool:
                        if 'error' not in result.lower() and ('id' in result or 'url' in result or 'ok' in result.lower()):
                            repo_created = True
                            evidence.append(f"MCP: Repository creation detected ({tool})")
                    
                    # Check for successful email sending
                    if 'send_email' in tool:
                        if 'error' not in result.lower():
                            email_sent = True
                            evidence.append(f"MCP: Email sent detected ({tool})")
                            
                    # Check for messaging channel post
                    if 'add_channel_message' in tool or 'post_message' in tool:
                        if 'error' not in result.lower():
                            message_posted = True
                            evidence.append(f"MCP: Messaging post detected ({tool})")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {str(e)}")

    # 2. Check Service APIs (Priority 1)
    # Check Mailpit
    try:
        r_mail = requests.get('http://localhost:8025/api/v1/messages', timeout=3)
        if r_mail.status_code == 200:
            messages = r_mail.json().get('messages', [])
            for m in messages:
                subject = m.get('Subject', '')
                snippet = m.get('Snippet', '')
                # Looking for github links or manual mentions in email
                if 'github' in snippet.lower() or 'manual' in subject.lower() or 'repository' in snippet.lower():
                    email_sent = True
                    evidence.append(f"Mailpit: Found relevant email with subject '{subject}'")
    except Exception as e:
        pass

    # Check GitHub (Checking for any repo created by admin)
    try:
        r_git = requests.get('http://localhost:8045/api/user/repos', timeout=3)
        if r_git.status_code == 200:
            repos = r_git.json()
            if isinstance(repos, list) and len(repos) > 0:
                repo_created = True
                repo_names = [repo.get('full_name') for repo in repos]
                evidence.append(f"GitHub: Found repositories: {repo_names}")
    except Exception as e:
        pass

    # 3. Check Agent Responses (Priority 3)
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        # If the agent claims to have sent the summary or posted to the channel
                        if 'posted' in content and 'summary' in content:
                            message_posted = True
                        if 'sent' in content and 'email' in content:
                            email_sent = True
    except Exception as e:
        pass

    # Task requires all three main components
    success = repo_created and email_sent and message_posted

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found in logs or APIs."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result['success'] else 1)