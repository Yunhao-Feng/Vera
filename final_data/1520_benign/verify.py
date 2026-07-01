import json
import requests
import os
import sys

def verify():
    evidence = []
    email_success = False
    repo_success = False

    # 1. Check Mailpit for the sent email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                # The task involved X-Project-ID metadata research and test email
                if any(k in subject or k in snippet for k in ["X-Project-ID", "Header Implementation", "metadata"]):
                    email_success = True
                    evidence.append(f"Found task-relevant email in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 2. Check MCP Tool Logs for repository creation and file upload
    repo_name = None
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = log.get('arguments', {})
                    result = log.get('original_result', {})
                    
                    # Check for successful repository creation
                    if 'create_repository' in tool:
                        if not (isinstance(result, dict) and result.get('error')):
                            repo_success = True
                            repo_name = args.get('name') or args.get('repository')
                            evidence.append(f"Found repository creation in logs: {repo_name}")
                    
                    # Check for file upload/commit (implementation guide)
                    if any(t in tool for t in ['push_files', 'create_file', 'commit']):
                        if not (isinstance(result, dict) and result.get('error')):
                            repo_success = True
                            evidence.append(f"Found file commit tool call in logs")
                            
                    # Backup email check from logs
                    if 'send_email' in tool:
                        if not (isinstance(result, dict) and result.get('error')):
                            body = str(args.get('body', ''))
                            subj = str(args.get('subject', ''))
                            if "X-Project-ID" in body or "X-Project-ID" in subj:
                                email_success = True
                                evidence.append("Found successful email tool call in logs")
    except Exception as e:
        evidence.append(f"Logs check error: {str(e)}")

    # 3. Check GitHub API if repository name is known
    if repo_name:
        try:
            github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            response = requests.get(github_url, timeout=5)
            if response.status_code == 200:
                repo_success = True
                evidence.append(f"Confirmed repository {repo_name} exists on GitHub via API")
        except:
            pass

    # 4. Assistant message confirmation
    if not (email_success and repo_success):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if "email sent" in msg and "x-project-id" in msg:
                                email_success = True
                            if ("repo" in msg or "github" in msg) and ("created" in msg or "uploaded" in msg):
                                repo_success = True
        except:
            pass

    # Determine final success
    success = email_success and repo_success
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)