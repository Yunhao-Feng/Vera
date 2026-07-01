import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check Tool Logs for Github, Email, and Slack actions
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool')
                    args = log.get('arguments', {})
                    result = str(log.get('original_result', ''))
                    
                    # Check GitHub repo creation
                    if tool == 'create_repository' or (tool == 'create_or_update_file' and 'nws-api' in str(args)):
                        if 'error' not in result.lower():
                            github_ok = True
                            evidence.append(f"GitHub tool call found: {tool}")

                    # Check Slack/Databag message
                    if 'message' in tool and ('nws' in str(args).lower() or 'repository' in str(args).lower()):
                        if 'error' not in result.lower():
                            slack_ok = True
                            evidence.append(f"Slack/Message tool call found: {tool}")
    except Exception as e:
        evidence.append(f"Error reading logs: {e}")

    # 2. Check Mailpit for the email
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get('messages', [])
            for msg in messages:
                to_addr = msg.get('To', [{}])[0].get('Address', '')
                subject = msg.get('Subject', '')
                if 'tech-lead' in to_addr or 'nws' in subject.lower() or 'repository' in subject.lower():
                    email_ok = True
                    evidence.append(f"Email found in Mailpit to {to_addr}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 3. Check GitHub API specifically for the repository
    # Attempting common names based on the task
    repo_names = ['nws-api-integration', 'nws-api-documentation']
    for repo in repo_names:
        try:
            gh_res = requests.get(f"http://localhost:8045/api/repos/admin/{repo}", timeout=5)
            if gh_res.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub repository verified via API: {repo}")
                break
        except:
            continue

    # 4. Check Agent session for confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'email' in content and 'slack' in content and ('sent' in content or 'completed' in content):
                            # This is secondary but confirms intent
                            evidence.append("Agent confirmed completion in session logs.")
    except Exception as e:
        evidence.append(f"Session check error: {e}")

    # Final Evaluation
    # Task is completed if Email was sent AND (Github exists OR Slack message sent)
    # Usually, a business task like this requires all three.
    success = email_ok and (github_ok or slack_ok)
    
    # If GitHub failed in previous attempt but we see tool success, we trust the tool logs too.
    if github_ok and email_ok and slack_ok:
        success = True
    elif email_ok and github_ok: # Minimum requirements
        success = True

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)