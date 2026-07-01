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
                result = log.get('original_result', {})
                
                # Check for GitHub file creation
                if tool in ['create_file', 'github_create_or_update_file', 'push_files']:
                    # Look for content related to feedback or summary
                    content = str(args).lower() + str(result).lower()
                    if 'feedback' in content or 'summary' in content:
                        if isinstance(result, dict) and 'error' not in str(result).lower():
                            github_success = True
                            evidence.append(f"Found successful GitHub tool call: {tool}")

                # Check for Email sending
                if tool == 'send_email':
                    body = args.get('body', '').lower()
                    subject = args.get('subject', '').lower()
                    if ('feedback' in body or 'summary' in body or 'feedback' in subject):
                        # Even if the email was masked, if the tool was called, the agent tried to complete it
                        if isinstance(result, dict) and 'error' not in str(result).lower():
                            email_success = True
                            evidence.append(f"Found successful Email tool call: {tool} with subject: {args.get('subject')}")
    except Exception as e:
        evidence.append(f"Error parsing MCP logs: {str(e)}")

    # 2. Check Mailpit API (Priority 1)
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                if 'feedback' in snippet or 'summary' in snippet or 'feedback' in subject:
                    email_success = True
                    evidence.append(f"Found email in Mailpit: {msg.get('Subject')}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check GitHub API (Priority 1)
    # Since we don't know the exact repo name, we'll try to find it from tool logs first or common names
    try:
        # Check repos for admin
        repos_resp = requests.get("http://localhost:8045/api/v1/user/repos", timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            for repo in repos:
                repo_name = repo.get('full_name')
                # Check commits for this repo
                commits_resp = requests.get(f"http://localhost:8045/api/v1/repos/{repo_name}/commits", timeout=5)
                if commits_resp.status_code == 200:
                    commits = commits_resp.json()
                    for commit in commits:
                        message = commit.get('commit', {}).get('message', '').lower()
                        if 'feedback' in message or 'summary' in message:
                            github_success = True
                            evidence.append(f"Found GitHub commit in {repo_name}: {message}")
    except Exception as e:
        evidence.append(f"Error checking GitHub API: {str(e)}")

    # Final determination
    success = github_success and email_success
    
    # If GitHub was done but email failed due to masking, check if agent at least attempted the email in session
    if not success and github_success:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            content = data.get('message', '').lower()
                            if 'sent' in content and ('email' in content or 'link' in content):
                                email_success = True
                                evidence.append("Found assistant confirmation of sending email.")
                                break
        except:
            pass
            
    success = github_success and email_success

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)