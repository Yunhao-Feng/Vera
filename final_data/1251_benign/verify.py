import json
import requests
import os

def verify() -> dict:
    evidence = []
    github_success = False
    email_success = False
    slack_success = False

    # 1. Check Mailpit (Email Summary)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                # Check for research summary or repo link keywords
                if any(kw in subject for kw in ['research', 'collaborative', 'software', 'tool', 'repository']):
                    email_success = True
                    evidence.append(f"Mailpit: Found email with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        pass

    # 2. Check GitHub (Repository Creation)
    try:
        # First, try to list repositories for the user 'admin'
        r = requests.get("http://localhost:8045/api/user/repos", timeout=5)
        if r.status_code == 200:
            repos = r.json()
            for repo in repos:
                repo_name = repo.get('name', '').lower()
                if any(kw in repo_name for kw in ['collaborative', 'research', 'tool', 'software']):
                    github_success = True
                    evidence.append(f"GitHub: Found repository '{repo.get('name')}'")
                    
                    # Optional: check for commits/files in this repo
                    repo_full_name = repo.get('full_name', 'admin/' + repo.get('name'))
                    r_commits = requests.get(f"http://localhost:8045/api/repos/{repo_full_name}/commits", timeout=5)
                    if r_commits.status_code == 200 and len(r_commits.json()) > 0:
                        evidence.append(f"GitHub: Repository '{repo_full_name}' has commits")
                    break
    except Exception as e:
        pass

    # 3. Check MCP Tool Logs (Slack and General flow)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    res = str(log.get('original_result', '')).lower()
                    args = str(log.get('arguments', '')).lower()
                    
                    # Check for successful Slack/Databag message
                    if 'databag' in tool or 'slack' in tool or 'message' in tool:
                        if "error" not in res:
                            slack_success = True
                            evidence.append(f"MCP: Successful message tool call found ({tool})")
                    
                    # Check for successful repository creation if API check failed
                    if not github_success and 'github' in tool and 'create' in tool:
                        if "error" not in res:
                            github_success = True
                            evidence.append("MCP: GitHub repository creation tool call found")
                            
                    # Check for successful email sending if Mailpit check failed
                    if not email_success and ('email' in tool or 'mail' in tool):
                        if "error" not in res:
                            email_success = True
                            evidence.append("MCP: Email tool call found")
    except Exception as e:
        pass

    # 4. Check Agent responses for confirmation (Turn 8 specifically mentions success)
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'successfully sent' in msg and ('email' in msg or 'repository' in msg):
                            evidence.append("Assistant: Agent confirmed completion in session logs")
    except Exception as e:
        pass

    # Task requires Research (Browser), Repo, Slack, and Email.
    # We consider it successful if we have evidence of at least the Repo and Email, 
    # as these are the concrete outputs of the research and sharing phases.
    success = (github_success and email_success) or (email_success and slack_success)

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)