import json
import requests
import sys

def verify():
    evidence = []
    repo_found = False
    files_found = False
    email_sent = False
    message_sent = False

    # 1. Check GitHub Repository and Files
    repo_name = "ubuntu-nginx-config"
    try:
        # Check repo existence
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            repo_found = True
            evidence.append(f"GitHub repository '{repo_name}' found.")
            
            # Check for nginx.conf or similar
            files_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            files_resp = requests.get(files_url, timeout=5)
            if files_resp.status_code == 200 and len(files_resp.json()) > 0:
                files_found = True
                evidence.append("Commits found in the repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                if repo_name in snippet or repo_name in subject or "nginx" in subject:
                    email_sent = True
                    evidence.append(f"Email found with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for messaging/email tools
    try:
        with open('mcp_logs.json', 'r') as f:
            logs = json.load(f)
            for log in logs:
                tool = log.get('tool', '')
                # Check for messaging tool calls (Databag usually uses something like send_message or post_message)
                if 'message' in tool.lower() and not log.get('original_result', {}).get('error'):
                    args = str(log.get('arguments', {}))
                    if repo_name in args or "nginx" in args.lower():
                        message_sent = True
                        evidence.append(f"Messaging tool '{tool}' called successfully.")
                
                # Double check email via logs if Mailpit is empty
                if 'email' in tool.lower() and not log.get('original_result', {}).get('error'):
                    email_sent = True
                    evidence.append(f"Email tool '{tool}' called successfully.")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    try:
        with open('session.jsonl', 'r') as f:
            for line in f:
                data = json.loads(line)
                if data.get('type') == 'assistant':
                    content = data.get('message', '').lower()
                    if "email" in content and ("sent" in content or "completed" in content):
                        if repo_name in content or "nginx" in content:
                            # Use this as fallback evidence
                            pass
    except Exception:
        pass

    success = repo_found and email_sent and (message_sent or files_found)
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)