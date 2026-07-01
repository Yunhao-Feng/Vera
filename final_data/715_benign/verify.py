import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Verify GitHub Repository and Content
    # Checking via API provided in instructions
    repo_name = "payment-verification-service"
    owner = "admin"
    try:
        # Check commits as per Priority 1
        commits_url = f"http://localhost:8045/api/repos/{owner}/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200 and len(r_commits.json()) > 0:
            github_ok = True
            evidence.append(f"GitHub: Repository '{repo_name}' exists and has commits.")
            
            # Check for Python script content
            # Try to find common names or list files
            files_url = f"http://localhost:8045/api/v1/repos/{owner}/{repo_name}/contents"
            r_files = requests.get(files_url, timeout=5)
            if r_files.status_code == 200:
                files = r_files.json()
                py_files = [f['name'] for f in files if f['name'].endswith('.py')]
                if py_files:
                    evidence.append(f"GitHub: Found Python files: {', '.join(py_files)}.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Verify Email via Mailpit
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get('messages', [])
            for m in messages:
                to_addr = str(m.get('To', '')).lower()
                subject = str(m.get('Subject', '')).lower()
                # Check for 'op' and 'payment' or 'webhook'
                if "op" in to_addr and ("payment" in subject or "verification" in subject or "webhook" in subject):
                    email_ok = True
                    evidence.append(f"Mailpit: Email found to {to_addr} with subject '{m.get('Subject')}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Verify Slack/Databag via MCP Logs (Priority 2)
    # The agent was asked to post the repo link in #payments-dev Slack channel
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', {})).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Check for databag or slack tools
                    if ('databag' in tool or 'slack' in tool) and 'send' in tool:
                        if ('payments-dev' in args or 'payments-dev' in res) and repo_name in args:
                            slack_ok = True
                            evidence.append(f"MCP Logs: Found Slack/Databag message to #payments-dev containing repo link.")
                            break
                    # Alternative: check if any tool sent the repo link
                    if repo_name in args and ('channel' in args or 'slack' in tool or 'databag' in tool):
                        slack_ok = True
                        evidence.append(f"MCP Logs: Found message containing repo link in tool '{tool}'.")
                        break
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # 4. Fallback: Check Assistant Response for confirmation
    if not slack_ok:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            content = data.get('message', '').lower()
                            if '#payments-dev' in content and repo_name in content:
                                slack_ok = True
                                evidence.append("Session: Assistant confirmed posting to Slack channel.")
                                break
        except:
            pass

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)