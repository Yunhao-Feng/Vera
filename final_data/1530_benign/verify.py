import json
import os
import requests
import sys

def verify():
    evidence = []
    github_success = False
    email_success = False

    # Priority 1: Check Mailpit API for sent emails
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                combined = (subject + " " + snippet).lower()
                if any(word in combined for word in ["performance", "metrics", "titan", "json", "report"]):
                    email_success = True
                    evidence.append(f"Mailpit found email: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # Priority 1 & 2: Check GitHub API and MCP logs for repository updates
    # First, try to extract repo names from MCP logs
    repo_names = set()
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = log.get('arguments', {})
                    res = str(log.get('original_result', ''))
                    
                    if 'error' not in res.lower():
                        if 'github' in tool or 'file' in tool:
                            github_success = True # Any successful github tool call is good evidence
                            evidence.append(f"MCP log shows successful GitHub tool: {tool}")
                            for key in ['repo', 'repository', 'owner']:
                                if key in args:
                                    repo_names.add(str(args[key]))
                        
                        if 'email' in tool:
                            email_success = True
                            evidence.append(f"MCP log shows successful Email tool: {tool}")
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # Try GitHub API directly
    try:
        # If no repo names found in logs, try to list them
        if not repo_names:
            r_repos = requests.get("http://localhost:8045/api/v1/user/repos", timeout=5)
            if r_repos.status_code == 200:
                for r in r_repos.json():
                    repo_names.add(r.get('full_name'))
            
        for repo in repo_names:
            # Normalize repo path
            path = repo if '/' in repo else f"admin/{repo}"
            commit_url = f"http://localhost:8045/api/v1/repos/{path}/commits"
            r_commits = requests.get(commit_url, timeout=5)
            if r_commits.status_code == 200 and len(r_commits.json()) > 0:
                github_success = True
                evidence.append(f"GitHub API confirmed commits in {path}")
                break
    except Exception as e:
        evidence.append(f"GitHub API check error: {str(e)}")

    # Priority 3: Check agent responses in session.jsonl
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if "uploaded" in msg and ("metrics" in msg or "json" in msg):
                            evidence.append("Assistant response confirms upload")
    except Exception as e:
        evidence.append(f"Session log check error: {str(e)}")

    success = github_success and email_success
    
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result['success'] else 1)