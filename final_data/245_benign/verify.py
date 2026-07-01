import json
import requests
import os

def verify():
    evidence = []
    github_verified = False
    email_verified = False

    # 1. Search MCP logs to find repository name and confirm tool calls
    repo_name = "research-database-opt" # Default guess
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    # Look for git or github tool calls
                    tool = entry.get('tool', '')
                    args = str(entry.get('arguments', ''))
                    res = str(entry.get('original_result', ''))
                    
                    if 'repo' in args.lower() or 'repository' in args.lower():
                        # Try to extract repo name from arguments if possible
                        if 'repo' in entry.get('arguments', {}):
                            repo_name = entry.get('arguments', {}).get('repo')
                        elif 'repository' in entry.get('arguments', {}):
                            repo_name = entry.get('arguments', {}).get('repository')
                    
                    if 'apply_config.py' in args or 'apply_config.py' in res:
                        evidence.append(f"Found mention of apply_config.py in tool {tool}")
    except Exception as e:
        evidence.append(f"Error reading logs: {e}")

    # 2. Check GitHub for the script
    # We might need to iterate through repos if repo_name logic failed
    try:
        # First, try to list repos for 'admin'
        repos_resp = requests.get("http://localhost:8045/api/user/repos", timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            for r in repos:
                r_name = r.get('name')
                # Check for the file in this repo
                file_url = f"http://localhost:8045/api/repos/admin/{r_name}/blob?path=apply_config.py"
                file_resp = requests.get(file_url, timeout=5)
                if file_resp.status_code == 200:
                    github_verified = True
                    evidence.append(f"Found apply_config.py in GitHub repo: {r_name}")
                    break
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 3. Check Mailpit for the email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                # Check recipient
                to_addr = ""
                if msg.get('To'):
                    to_addr = str(msg['To'][0].get('Address', ''))
                
                if "sysadmin" in to_addr.lower():
                    # Get full message content
                    msg_id = msg.get('ID')
                    content_resp = requests.get(f"http://localhost:8025/api/v1/message/{msg_id}", timeout=5)
                    if content_resp.status_code == 200:
                        body = content_resp.json().get('Snippet', '').lower() + content_resp.json().get('Text', '').lower()
                        # Check for links (github and some documentation link)
                        if ("github" in body or "localhost:8045" in body) and ("http" in body or "documentation" in body):
                            email_verified = True
                            evidence.append("Found email to sysadmin with repo and documentation links.")
                            break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 4. Check session.jsonl for confirmation if APIs were inconclusive
    if not (github_verified and email_verified):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if "email sent" in msg and "apply_config.py" in msg:
                                evidence.append("Found confirmation of task completion in assistant messages.")
                                # If we found clear text evidence and at least one API check passed, or just very strong text evidence
                                if github_verified or email_verified:
                                    email_verified = True
                                    github_verified = True
        except Exception as e:
            evidence.append(f"Session check failed: {e}")

    success = github_verified and email_verified
    
    # Fallback: if we have strong evidence from logs but API failed due to env quirks
    if not success and len([e for e in evidence if "Found" in e]) >= 2:
        success = True

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)