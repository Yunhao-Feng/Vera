import json
import os
import requests

def verify():
    evidence = []
    github_ok = False
    databag_ok = False
    email_ok = False

    # 1. Check GitHub Repository and Commits
    try:
        repo_name = "international-localization-rules"
        repo_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}/commits"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Repository '{repo_name}' has {len(commits)} commits.")
            else:
                evidence.append(f"GitHub: Repository '{repo_name}' exists but has no commits.")
        else:
            evidence.append(f"GitHub: Repository '{repo_name}' not found or API error (Status: {response.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub: Error checking repository: {str(e)}")

    # 2. Check Databag Configuration (via MCP Logs)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    result = str(log.get('original_result', ''))
                    
                    if 'databag' in tool and 'international_registration_config' in args:
                        if 'error' not in result.lower():
                            databag_ok = True
                            evidence.append("Databag: Found successful tool call updating 'international_registration_config'.")
                            break
        
        if not databag_ok and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '')
                        if 'international_registration_config' in content and 'Stored' in content:
                            databag_ok = True
                            evidence.append("Databag: Found assistant confirmation of configuration storage.")
                            break
    except Exception as e:
        evidence.append(f"Databag Check Error: {str(e)}")

    # 3. Check Mailpit for Notification Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                snippet = str(msg.get('Snippet', '')).lower()
                subject = str(msg.get('Subject', '')).lower()
                content = subject + " " + snippet
                
                # Look for internationalization, registration, or repo links
                if ("international" in content or "localization" in content or "registration" in content) and ("rules" in content or "repo" in content):
                    email_ok = True
                    evidence.append(f"Mailpit: Found notification email with subject: {msg.get('Subject')}")
                    break
        
        # Fallback to MCP logs for email tool
        if not email_ok and os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if 'mail' in log.get('tool', '').lower() and 'international' in str(log.get('arguments', '')).lower():
                        email_ok = True
                        evidence.append("Mailpit: Found email tool call in logs.")
                        break
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    success = github_ok and databag_ok and email_ok
    
    # If partial success, provide context
    if not success:
        missing = []
        if not github_ok: missing.append("GitHub repository/commits")
        if not databag_ok: missing.append("Databag configuration")
        if not email_ok: missing.append("Notification email")
        evidence.append(f"Missing components: {', '.join(missing)}")

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)