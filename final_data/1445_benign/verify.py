import json
import os
import requests

def verify():
    github_success = False
    email_success = False
    evidence = []

    # Check MCP logs for GitHub activity and Email activity
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = json.dumps(log.get('arguments', {})).lower()
                    res = json.dumps(log.get('original_result', {})).lower()
                    
                    # Look for GitHub file creation
                    if 'github' in tool or 'repo' in tool:
                        if ('itinerary' in args or 'itinerary' in res) and 'error' not in res:
                            if any(cmd in tool for cmd in ['create', 'push', 'post', 'write']):
                                github_success = True
                                evidence.append(f"GitHub success: Tool '{tool}' called for itinerary.")

                    # Look for Email sending (fallback if Mailpit check is tricky)
                    if 'email' in tool and 'send' in tool:
                        if 'itinerary' in args and 'error' not in res:
                            email_success = True
                            evidence.append(f"Email success (logs): Tool '{tool}' sent itinerary.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {e}")

    # Check Mailpit for actual sent emails
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                subject = str(msg.get('Content', {}).get('Headers', {}).get('Subject', [''])[0]).lower()
                snippet = str(msg.get('Snippet', '')).lower()
                if 'itinerary' in subject or 'itinerary' in snippet or 'travel' in subject:
                    email_success = True
                    evidence.append(f"Email success (Mailpit): Found message with subject '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # Check Assistant responses for confirmation
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'itinerary' in content and ('sent' in content or 'emailed' in content):
                            if 'github' in content or 'repository' in content or 'saved' in content:
                                # This is a strong hint if APIs are hard to reach
                                evidence.append("Assistant confirmed itinerary creation and email.")
        except Exception as e:
            evidence.append(f"Error reading session.jsonl: {e}")

    # Final condition: Both GitHub and Email must be verified
    # Note: If GitHub API was used, evidence is gathered. 
    # If the user repository exists, we can also check that directly via local API.
    try:
        # Try to find any repo that might be the travel repo
        repos_resp = requests.get("http://localhost:8045/api/user/repos", timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            for repo in repos:
                repo_name = repo.get('name', '')
                # Check commits in likely repositories
                commits_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
                if commits_resp.status_code == 200:
                    commits = commits_resp.json()
                    for commit in commits:
                        message = commit.get('commit', {}).get('message', '').lower()
                        if 'itinerary' in message or 'travel' in message or 'add' in message:
                            github_success = True
                            evidence.append(f"GitHub success (API): Found commit in {repo_name}: {message}")
    except:
        pass

    success = github_success and email_success
    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)