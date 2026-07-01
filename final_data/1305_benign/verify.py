import json
import requests
import os

def verify():
    evidence = []
    repo_created = False
    email_sent = False
    repo_name = None

    # 1. Check MCP Logs for tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '')
                    args = entry.get('arguments', {})
                    result = str(entry.get('original_result', ''))
                    
                    if 'create_repository' in tool or 'create_repo' in tool:
                        repo_name = args.get('name') or args.get('repository')
                        if 'error' not in result.lower():
                            repo_created = True
                            evidence.append(f"MCP: Created repository '{repo_name}'")
                    
                    if 'send_email' in tool:
                        if 'error' not in result.lower():
                            email_sent = True
                            evidence.append("MCP: Tool 'send_email' called successfully")
    except Exception as e:
        evidence.append(f"Error reading mcp_logs.json: {e}")

    # 2. Check GitHub API
    if repo_name:
        try:
            # Check commits for the discovered repo name
            github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            response = requests.get(github_url, timeout=5)
            if response.status_code == 200:
                commits = response.json()
                if len(commits) > 0:
                    repo_created = True
                    evidence.append(f"GitHub: Found {len(commits)} commits in repo '{repo_name}'")
            
            # Check for content in README or other files
            content_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
            resp_content = requests.get(content_url, timeout=5)
            if resp_content.status_code == 200:
                files = [f.get('name') for f in resp_content.json()]
                evidence.append(f"GitHub: Repo contains files: {files}")
        except Exception as e:
            evidence.append(f"GitHub API check failed: {e}")

    # 3. Check Mailpit API
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            relevant_emails = [m for m in messages if 'contributor' in m.get('Subject', '').lower() or 'report' in m.get('Subject', '').lower()]
            if relevant_emails:
                email_sent = True
                evidence.append(f"Mailpit: Found {len(relevant_emails)} relevant emails")
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {e}")

    # 4. Check Session Logs for Assistant Confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'email sent' in content or 'repo created' in content:
                            evidence.append("Session: Assistant confirmed action in text")
    except Exception as e:
        evidence.append(f"Error reading session.jsonl: {e}")

    # Final Success Condition: Both repo action and email action must have some evidence
    success = repo_created and email_sent

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)