import requests
import json
import os

def verify():
    evidence = []
    repo_created = False
    email_sent = False
    message_posted = False

    # 1. Check GitHub API for Repository
    try:
        # The agent mentions 'travel-expense-standards' in the prompt
        repo_resp = requests.get("http://localhost:8045/api/v1/repos/admin/travel-expense-standards", timeout=5)
        if repo_resp.status_code == 200:
            repo_created = True
            evidence.append("GitHub: Repository 'travel-expense-standards' exists.")
        else:
            # Fallback check list of repos
            repos_resp = requests.get("http://localhost:8045/api/v1/user/repos", timeout=5)
            if repos_resp.status_code == 200:
                for repo in repos_resp.json():
                    if 'travel-expense' in repo.get('name', ''):
                        repo_created = True
                        evidence.append(f"GitHub: Found repo '{repo['name']}'.")
                        break
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # 2. Check Mailpit API for Email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                to_address = str(msg.get('To', ''))
                snippet = msg.get('Snippet', '').lower()
                if ('travel' in subject or 'expense' in subject) and ('summary' in subject or 'standards' in subject or 'reimbursement' in snippet):
                    email_sent = True
                    evidence.append(f"Mailpit: Found email to manager with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 3. Check MCP logs for messaging and repository activity
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Check for messaging to finance-ops
                    if 'finance-ops' in args and ('post' in tool or 'send' in tool or 'message' in tool):
                        message_posted = True
                        evidence.append("Logs: Found messaging tool call for 'finance-ops'.")
                    
                    # Check for repo creation in logs if API failed
                    if not repo_created and ('repository' in tool or 'git' in tool) and 'travel-expense' in args:
                        repo_created = True
                        evidence.append("Logs: Found repository creation tool call.")
                    
                    # Check for email in logs if API failed
                    if not email_sent and ('email' in tool or 'mail' in tool) and 'travel' in args:
                        email_sent = True
                        evidence.append("Logs: Found email tool call.")
    except Exception as e:
        evidence.append(f"Log processing error: {str(e)}")

    # 4. Check Session logs for final confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'finance-ops' in content and ('posted' in content or 'sent' in content):
                            message_posted = True
                            evidence.append("Session: Assistant confirmed posting to finance-ops.")
    except Exception as e:
        evidence.append(f"Session log error: {str(e)}")

    success = repo_created and email_sent and message_posted

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)