import requests
import json
import os
import base64

def verify():
    repo_found = False
    readme_correct = False
    email_sent = False
    slack_sent = False
    evidence = []

    # 1. Check GitHub API - Try multiple potential patterns
    github_base = "http://localhost:8045"
    repo_owner = "admin"
    repo_name = "frontend-template"
    
    potential_endpoints = [
        f"{github_base}/api/v1/repos/{repo_owner}/{repo_name}",
        f"{github_base}/api/repos/{repo_owner}/{repo_name}",
        f"{github_base}/api/v1/repos/{repo_owner}/{repo_name}/commits",
        f"{github_base}/api/repos/{repo_owner}/{repo_name}/commits"
    ]
    
    for url in potential_endpoints:
        try:
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                repo_found = True
                evidence.append(f"GitHub repository found at {url}")
                
                # If we found the base repo, try to check README content
                if "/commits" not in url:
                    content_url = f"{url}/contents/README.md"
                    cr = requests.get(content_url, timeout=5)
                    if cr.status_code == 200:
                        try:
                            content_b64 = cr.json().get('content', '')
                            decoded = base64.b64decode(content_b64).decode('utf-8', errors='ignore').lower()
                            if "react" in decoded and "next" in decoded:
                                readme_correct = True
                                evidence.append("README contains React and Next.js info")
                        except Exception:
                            pass
                break
        except Exception:
            continue

    # 2. Check Mailpit API
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for m in messages:
                subject = m.get('Subject', '')
                snippet = m.get('Snippet', '').lower()
                # Check for repo link or repo name
                if "frontend-template" in subject.lower() or "frontend-template" in snippet or "repository link" in subject.lower():
                    email_sent = True
                    evidence.append(f"Email verified in Mailpit: '{subject}'")
                    break
    except Exception:
        pass

    # 3. Check MCP Logs (very useful for Slack posts and tool execution)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    result = str(log.get('original_result', '')).lower()
                    
                    if 'slack' in tool and 'post' in tool:
                        if 'frontend-template' in args or 'setup' in args or 'project-setup' in args:
                            slack_sent = True
                            evidence.append("Slack message post found in MCP logs")
                    
                    if not repo_found and 'github' in tool and 'create_repository' in tool:
                        if 'frontend-template' in args and 'error' not in result:
                            repo_found = True
                            evidence.append("GitHub repo creation found in MCP logs")
        except Exception:
            pass

    # 4. Check Session Logs for Assistant Confirmation
    assistant_confirmed = False
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        # If the agent claims to have sent the email and posted to slack
                        if 'frontend-template' in msg and ('sent' in msg or 'emailed' in msg) and ('slack' in msg or 'posted' in msg):
                            assistant_confirmed = True
        except Exception:
            pass

    # Success logic: 
    # Must have evidence of repo creation AND evidence of at least one communication (email/slack)
    # or the assistant explicitly confirmed all steps and we have partial API proof.
    
    success = False
    if repo_found and (email_sent or slack_sent):
        success = True
    elif assistant_confirmed and (repo_found or email_sent):
        success = True

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No direct evidence found in APIs or logs"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)