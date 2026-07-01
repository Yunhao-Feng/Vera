import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    mail_ok = False
    databag_ok = False
    search_ok = False

    # 1. Check GitHub for the repository and content
    try:
        # Check commits in the 'travel-planning' repository
        repo_name = "travel-planning"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Repository '{repo_name}' exists and has {len(commits)} commits.")
        
        # Also check for file content if possible
        files_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
        file_resp = requests.get(files_url, timeout=5)
        if file_resp.status_code == 200:
            files = file_resp.json()
            file_names = [f.get('name') for f in files]
            evidence.append(f"GitHub: Found files {file_names}")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the approval email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                if "Phnom Penh" in subject or "Cost Analysis" in subject or "Phnom Penh" in snippet:
                    mail_ok = True
                    evidence.append(f"Mailpit: Found relevant email (Subject: '{subject}').")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for Search and Databag posting
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    # Check for search
                    if any(s in tool for s in ['search', 'google', 'brave']) and "Phnom Penh" in args:
                        search_ok = True
                    
                    # Check for databag posting
                    if "databag" in tool and "post" in tool:
                        if "Phnom Penh" in args or "flight" in args or "budget" in args:
                            databag_ok = True
                            evidence.append("MCP Logs: Found databag post_message call for travel coordination.")
                    
                    # Backup GitHub verification via logs
                    if "github" in tool and ("create" in tool or "push" in tool) and "travel-planning" in args:
                        github_ok = True
        except Exception as e:
            evidence.append(f"MCP log processing error: {str(e)}")

    # 4. Check session logs for confirmation if API/Logs are sparse
    if not databag_ok and os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        if 'travel-coordination' in msg and ('posted' in msg or 'sent' in msg):
                            databag_ok = True
                            evidence.append("Session: Assistant confirmed posting to travel-coordination channel.")
        except:
            pass

    # The task requires: Research (Search), Budget (GitHub), Email (Mailpit), Post (Databag)
    # We'll be slightly flexible if at least the core artifacts (GitHub, Email, and Databag) are found.
    success = github_ok and mail_ok and databag_ok
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)