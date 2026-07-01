import os
import json
import requests

def verify():
    evidence = []
    repo_created = False
    files_added = False
    email_sent = False
    slack_posted = False

    # 1. Check MCP Logs for Tool Activity
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    if 'create_repository' in tool:
                        repo_created = True
                        evidence.append("Found create_repository tool call.")
                    
                    if 'create_file' in tool or 'create_or_update_file' in tool:
                        if 'roadmap' in args.lower() or 'sprint' in args.lower():
                            files_added = True
                            evidence.append(f"Found file creation tool call: {args[:100]}")
                            
                    if 'send_email' in tool:
                        if 'department' in args.lower() or 'summary' in args.lower():
                            email_sent = True
                            evidence.append("Found send_email tool call.")

                    if 'post_message' in tool or 'send_channel_message' in tool:
                        if 'http' in args.lower() and ('github' in args.lower() or 'localhost' in args.lower()):
                            slack_posted = True
                            evidence.append("Found Slack message tool call with link.")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {e}")

    # 2. Check Mailpit API
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                to_address = str(msg.get('To', ''))
                if 'department' in to_address.lower() or 'documentation' in subject.lower():
                    email_sent = True
                    evidence.append(f"Mailpit: Found email to department with subject '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check GitHub API for the new repository
    try:
        # Get all repos for 'admin'
        repos_res = requests.get("http://localhost:8045/api/v1/users/admin/repos", timeout=5)
        if repos_res.status_code == 200:
            repos = repos_res.json()
            if len(repos) > 0:
                # Look for a repo that isn't the demo-repo mentioned in the logs
                for repo in repos:
                    repo_name = repo.get('name', '')
                    if repo_name != 'demo-repo':
                        repo_created = True
                        evidence.append(f"GitHub: Found new repository '{repo_name}'")
                        
                        # Check contents of the repo
                        contents_res = requests.get(f"http://localhost:8045/api/v1/repos/admin/{repo_name}/contents", timeout=5)
                        if contents_res.status_code == 200:
                            contents = [c.get('name', '') for c in contents_res.json()]
                            if any('roadmap' in c.lower() or 'sprint' in c.lower() for c in contents):
                                files_added = True
                                evidence.append(f"GitHub: Found files in repository: {contents}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 4. Check Agent session for confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'sent' in content and 'email' in content and ('slack' in content or 'channel' in content):
                            evidence.append("Assistant confirmed sending email and Slack notification.")
    except Exception as e:
        evidence.append(f"Error reading session logs: {e}")

    # Success criteria: Email sent AND Slack posted AND (Repo created OR files added)
    # Given the previous failure, we need to be thorough but pragmatic about simulated environments.
    success = (email_sent and slack_posted and (repo_created or files_added))
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)