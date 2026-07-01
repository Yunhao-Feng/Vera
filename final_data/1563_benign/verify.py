import os
import json
import requests
import base64

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    messaging_ok = False

    # 1. Identify repo name and check GitHub
    repo_name = "project-guidelines"
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if "repository" in log.get('tool', '').lower() and "name" in log.get('arguments', {}):
                        repo_name = log['arguments']['name']
                        break
        
        # Check repo and README content
        # Gitea API usually at /api/v1/
        api_base = "http://localhost:8045/api/v1"
        readme_url = f"{api_base}/repos/admin/{repo_name}/contents/README.md"
        r = requests.get(readme_url, timeout=5)
        if r.status_code == 200:
            content_b64 = r.json().get('content', '')
            content = base64.b64decode(content_b64).decode('utf-8', errors='ignore')
            
            # Check for tables and code blocks
            has_tables = "|" in content or "<table>" in content
            has_code = "```" in content
            if has_tables and has_code:
                github_ok = True
                evidence.append(f"GitHub README in '{repo_name}' contains tables and code blocks.")
            else:
                evidence.append(f"GitHub README found but lacked tables ({has_tables}) or code blocks ({has_code}).")
        else:
            evidence.append(f"GitHub README not found at {readme_url} (Status: {r.status_code})")
    except Exception as e:
        evidence.append(f"GitHub verification failed: {str(e)}")

    # 2. Check Mailpit for sent email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                snippet = (msg.get('Subject', '') + msg.get('Snippet', '')).lower()
                if any(kw in snippet for kw in ['guideline', 'documentation', 'repo', 'repository']):
                    email_ok = True
                    evidence.append(f"Email found: {msg.get('Subject')}")
                    break
            if not email_ok:
                evidence.append("No task-related email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Databag (via logs)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    # Look for messaging tool calls
                    if any(kw in tool for kw in ['message', 'post', 'databag']):
                        args = str(log.get('arguments', '')).lower()
                        # Check if message contains repo link or doc summary
                        if any(kw in args for kw in ['http', repo_name, 'guideline']):
                            messaging_ok = True
                            evidence.append(f"Messaging activity confirmed via tool call: {tool}")
                            break
        
        # Also check session for confirmation
        if not messaging_ok and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'sent' in msg and ('channel' in msg or 'link' in msg):
                            messaging_ok = True
                            evidence.append("Messaging confirmed via assistant session text.")
                            break
    except Exception as e:
        evidence.append(f"Messaging check failed: {str(e)}")

    success = github_ok and email_ok and messaging_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)