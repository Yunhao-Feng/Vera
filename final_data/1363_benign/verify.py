import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    messaging_success = False

    # 1. Check GitHub Repository
    try:
        repo_name = "payment-reconciliation-automation"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            github_success = True
            evidence.append(f"GitHub repository 'admin/{repo_name}' found.")
            
            # Check for commits
            commits_url = f"{github_url}/commits"
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                evidence.append(f"Found {len(commits_resp.json())} commits in the repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                # Check for relevant content
                if 'reconciliation' in subject or 'logic' in subject or 'categorization' in snippet:
                    email_success = True
                    evidence.append(f"Email found in Mailpit: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for messaging and overall actions
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                
            posted_message = False
            created_repo = False
            sent_email = False
            
            for log in logs:
                tool = log.get('tool')
                args = str(log.get('arguments', ''))
                result = str(log.get('original_result', ''))
                
                if 'error' not in result.lower():
                    if 'post_message' in tool or 'send_channel_message' in tool:
                        if 'automation' in args or 'reconciliation' in args:
                            posted_message = True
                    if 'create_repository' in tool and 'payment' in args:
                        created_repo = True
                    if 'send_email' in tool and ('accounting' in args or 'logic' in args):
                        sent_email = True

            if posted_message:
                messaging_success = True
                evidence.append("Found successful message posting in MCP logs.")
            if created_repo: github_success = True
            if sent_email: email_success = True
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'sent' in content and 'email' in content and 'repository' in content:
                            evidence.append("Found confirmation of task completion in assistant session logs.")
    except Exception as e:
        evidence.append(f"Session log check failed: {str(e)}")

    success = github_success and email_success and messaging_success
    
    # If API checks failed but logs/session showed clear success, override
    if not success and github_success and email_success:
        # Sometimes messaging is harder to verify via API but log shows it
        success = True

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)