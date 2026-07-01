import json
import requests
import os

def verify():
    success_github = False
    success_email = False
    success_databag = False
    evidence = []

    # 1. Check GitHub for repository and content
    repo_name = "wealth-management-strategy-2025"
    try:
        # Check if repo exists and has commits
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                success_github = True
                evidence.append(f"GitHub: Repository '{repo_name}' found with {len(commits)} commits.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for sent emails
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                if "investment strategy" in snippet or "investment strategy" in subject or "portfolio" in snippet:
                    success_email = True
                    evidence.append(f"Mailpit: Email found with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for channel message and general task flow
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                
            found_databag = False
            found_email_tool = False
            found_repo_tool = False
            
            for entry in logs:
                tool = entry.get('tool', '')
                # Look for successful tool calls related to the task
                if 'original_result' in entry and 'error' not in entry['original_result']:
                    if 'send_channel_message' in tool or 'post_message' in tool:
                        found_databag = True
                    if 'send_email' in tool:
                        found_email_tool = True
                    if 'create_repository' in tool or 'create_file' in tool:
                        found_repo_tool = True
            
            if found_databag:
                success_databag = True
                evidence.append("MCP Logs: Evidence of channel message sent.")
            if found_email_tool: success_email = True
            if found_repo_tool: success_github = True
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'email sent' in msg and 'repository' in msg:
                            evidence.append("Session: Assistant confirmed completion of email and repository.")
    except Exception as e:
        evidence.append(f"Session check error: {str(e)}")

    # The core requirements are the strategy documentation (GitHub), the email, and the team notification.
    # We consider success if we have evidence for the repository and either the email or the channel message.
    is_success = success_github and (success_email or success_databag)

    return {
        "success": is_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)