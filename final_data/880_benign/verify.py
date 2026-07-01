import json
import requests
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. Check GitHub Repository
    try:
        # Based on task and turns, the repo name is likely hotel-guest-management-sdk
        repo_name = "hotel-guest-management-sdk"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        resp = requests.get(repo_url, timeout=5)
        if resp.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub repository 'admin/{repo_name}' exists.")
            # Check for files
            files_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
            files_resp = requests.get(files_url, timeout=5)
            if files_resp.status_code == 200 and len(files_resp.json()) > 0:
                evidence.append(f"Repository has {len(files_resp.json())} files.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for Implementation Strategy Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                if "implementation strategy" in subject or "implementation strategy" in snippet or "rollout" in subject:
                    email_ok = True
                    evidence.append(f"Found implementation strategy email: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for Messaging Activity
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', '')).lower()
                    result = str(log.get('original_result', ''))
                    
                    # Look for message posting or channel creation
                    if tool in ['post_message', 'create_channel', 'send_message']:
                        if 'hotel' in args or 'sdk' in args or 'integration' in args:
                            message_ok = True
                            evidence.append(f"Found messaging activity in MCP logs: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check Agent Session Responses as fallback/confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'created channel' in content and 'integrations' in content:
                            message_ok = True
                        if 'emailed' in content and 'strategy' in content:
                            email_ok = True
    except Exception:
        pass

    success = github_ok and (email_ok or message_ok)
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)