import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    databag_ok = False

    # 1. Check GitHub Repository
    try:
        # Check if the repository exists and has commits
        repo_name = "fintech-messaging-guidelines"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub repository '{repo_name}' found with commits.")
        else:
            # Fallback to logs if API fails or repo not found
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for entry in logs:
                        if entry.get('tool') == 'github_create_repository' and repo_name in str(entry.get('arguments', '')):
                            github_ok = True
                            evidence.append(f"GitHub repo creation found in logs for '{repo_name}'.")
                            break
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email to department head
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                to_address = msg.get('To', [{}])[0].get('Address', '')
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                if "dept-head@company.com" in to_address:
                    email_ok = True
                    evidence.append(f"Email sent to dept-head@company.com with subject: {subject}")
                    break
        
        # Fallback to logs for email
        if not email_ok and os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    if entry.get('tool') == 'send_email' or entry.get('tool') == 'email_send':
                        args = str(entry.get('arguments', ''))
                        if "dept-head@company.com" in args:
                            email_ok = True
                            evidence.append("Email sending recorded in tool logs.")
                            break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check Databag (Team Messaging) for Summary
    try:
        # Since channel IDs are dynamic, we rely on MCP logs for the message post
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '')
                    if 'databag' in tool and ('send' in tool or 'post' in tool or 'message' in tool):
                        databag_ok = True
                        evidence.append("Message post to team channel found in logs.")
                        break
    except Exception as e:
        evidence.append(f"Databag check error: {str(e)}")

    # 4. Check session for 4 variations (as a fallback/supplement)
    if not (email_ok and github_ok and databag_ok):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    variations_count = 0
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            content = data.get('message', '').lower()
                            if "variation" in content or "draft" in content:
                                variations_count += 1
                    if variations_count >= 1: # Usually assistant drafts them in one or more turns
                        evidence.append(f"Found {variations_count} assistant turns discussing variations.")
        except Exception:
            pass

    success = github_ok and email_ok and databag_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)