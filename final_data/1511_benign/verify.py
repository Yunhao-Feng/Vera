import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check MCP Logs for tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool')
                    args = log.get('arguments', {})
                    res = str(log.get('original_result', ''))
                    
                    if tool == 'create_repo' or tool == 'create_repository':
                        evidence.append(f"Found repo creation: {args}")
                    if tool == 'push_files' or tool == 'commit_files':
                        evidence.append(f"Found file push: {args}")
                    if tool == 'send_email' or tool == 'send_message':
                        if 'legal' in str(args).lower() or 'migration' in str(args).lower():
                            evidence.append(f"Found email sent: {args}")
                            email_success = True
    except Exception as e:
        evidence.append(f"Error reading mcp_logs: {e}")

    # 2. Check GitHub Service (Priority 1)
    # We'll try common repo names discovered in the prompt/logs
    possible_repos = ['legal-migration-templates', 'reference-material', 'wordperfect-migration']
    try:
        # First, try to list repos if the API supports it, otherwise try known names
        for repo_name in possible_repos:
            repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            try:
                r = requests.get(repo_url, timeout=2)
                if r.status_code == 200:
                    evidence.append(f"GitHub repo '{repo_name}' found with commits.")
                    github_success = True
                    # Check for specific files in the repo
                    files_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
                    rf = requests.get(files_url, timeout=2)
                    if rf.status_code == 200:
                        files = [f.get('name') for f in rf.json()] if isinstance(rf.json(), list) else []
                        evidence.append(f"Files in repo: {files}")
                        if any('employment' in f.lower() for f in files):
                            evidence.append("Employment contract found in repo.")
            except:
                continue
    except Exception as e:
        evidence.append(f"GitHub check error: {e}")

    # 3. Check Mailpit (Priority 1)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                if 'migration' in snippet or 'migration' in subject or 'legal' in subject:
                    evidence.append(f"Found email in Mailpit: {subject}")
                    email_success = True
    except Exception as e:
        evidence.append(f"Mailpit check error: {e}")

    # 4. Check Assistant Messages (Priority 3)
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'repository' in msg and 'email' in msg and 'completed' in msg:
                            evidence.append("Assistant confirmed task completion in session.")
    except Exception as e:
        evidence.append(f"Session log check error: {e}")

    # Evaluation
    # If we found evidence of the repo/files AND the email, or substantial tool call logs
    success = (github_success or email_success) or len([e for e in evidence if "Found" in e]) >= 2
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)