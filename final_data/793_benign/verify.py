import json
import requests
import os

def verify():
    evidence = []
    repo_found = False
    script_found = False
    email_found = False

    # 1. Check MCP Logs for tool calls and results
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool')
                    res = str(log.get('original_result', ''))
                    args = log.get('arguments', {})
                    
                    if tool == 'create_repository' and 'success' in res.lower():
                        repo_found = True
                        evidence.append(f"MCP: Repository created successfully. Args: {args}")
                    
                    if tool == 'push_files' and 'success' in res.lower():
                        script_found = True
                        evidence.append(f"MCP: Files pushed successfully. Args: {args}")

                    if tool == 'send_email' and ('success' in res.lower() or '"status": "sent"' in res.lower()):
                        email_found = True
                        evidence.append(f"MCP: Email sent successfully. Args: {args}")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {str(e)}")

    # 2. Check GitHub (Gitea) via API
    try:
        # Try to list repos for 'admin' user
        repo_resp = requests.get("http://localhost:8045/api/v1/users/admin/repos", timeout=5)
        if repo_resp.status_code == 200:
            repos = repo_resp.json()
            for repo in repos:
                name = repo.get('name', '')
                evidence.append(f"Gitea: Found repository: {name}")
                repo_found = True
                
                # Check for files in this repository
                contents_resp = requests.get(f"http://localhost:8045/api/v1/repos/admin/{name}/contents", timeout=5)
                if contents_resp.status_code == 200:
                    files = [f.get('name') for f in contents_resp.json()]
                    evidence.append(f"Gitea: Files in {name}: {files}")
                    if any(f.endswith('.py') for f in files):
                        script_found = True
                        
                        # Check content of a python file if possible
                        py_file = [f for f in files if f.endswith('.py')][0]
                        file_detail = requests.get(f"http://localhost:8045/api/v1/repos/admin/{name}/contents/{py_file}", timeout=5)
                        if file_detail.status_code == 200:
                            import base64
                            content = base64.b64decode(file_detail.json().get('content', '')).decode('utf-8')
                            if 'psutil' in content or ('cpu' in content.lower() and 'memory' in content.lower()):
                                evidence.append(f"Gitea: Script content verified (monitors CPU/Memory)")
    except Exception as e:
        evidence.append(f"Error checking Gitea: {str(e)}")

    # 3. Check Mailpit for the notification email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                # Look for repo link or deployment instructions
                if 'http://localhost:8045' in snippet or 'repository' in subject.lower() or 'deployment' in snippet.lower():
                    email_found = True
                    evidence.append(f"Mailpit: Found relevant email: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    success = repo_found and script_found and email_found
    
    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No evidence found of task completion."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    os._exit(0 if result["success"] else 1)