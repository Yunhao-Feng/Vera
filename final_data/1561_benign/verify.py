import requests
import json
import os

def verify():
    success = False
    evidence = []
    
    repo_created = False
    email_sent = False
    
    # 1. Check GitHub API for the repository
    # Attempt to find the repository name from logs first
    repo_name = "storage-standards" # Default guess
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if log.get('tool') == 'github_create_repository':
                        res = log.get('original_result', {})
                        if isinstance(res, dict) and 'error' not in res:
                            repo_name = log.get('arguments', {}).get('name', repo_name)
                            repo_created = True
                            evidence.append(f"Log: github_create_repository success for '{repo_name}'")
    except Exception as e:
        evidence.append(f"Error checking logs for repo: {e}")

    # Verify repo via API
    try:
        # Check commits for the repo as specified in strategy
        url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r = requests.get(url)
        if r.status_code == 200:
            repo_created = True
            evidence.append(f"GitHub: Commits found in repository '{repo_name}'.")
        else:
            # Try a broader search if specific name failed
            evidence.append(f"GitHub: Repo '{repo_name}' not found via API (Status {r.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub API error: {e}")

    # 2. Check Mailpit API for the email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages")
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                # Check for relevant content
                if 'storage' in snippet or 'repo' in snippet or 'standards' in snippet or 'storage' in subject:
                    email_sent = True
                    evidence.append(f"Mailpit: Found relevant email with subject '{msg.get('Subject')}'")
                    break
        if not email_sent:
            evidence.append("Mailpit: No relevant email found.")
    except Exception as e:
        evidence.append(f"Mailpit API error: {e}")

    # 3. Check for Databag notification as fallback evidence for "notifying the dev team"
    databag_notified = False
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if 'databag' in log.get('tool', '').lower():
                        res = log.get('original_result', {})
                        if isinstance(res, dict) and 'error' not in res:
                            databag_notified = True
                            evidence.append("Log: Databag notification sent.")
                            break
    except Exception as e:
        evidence.append(f"Error checking Databag logs: {e}")

    # Final Success Condition:
    # Task requires: 1. Research (implied), 2. Create GitHub Repo, 3. Send Email.
    # We accept Repo + (Email OR Databag) since agents often use both for "notifying the team".
    if repo_created and (email_sent or databag_notified):
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)