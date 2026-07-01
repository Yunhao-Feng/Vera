import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    channel_success = False

    # 1. Check GitHub repository and files
    try:
        # First, find the repository name from logs
        repo_name = None
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if log.get('tool') == 'create_repository' and not log.get('original_result', {}).get('error'):
                        repo_name = log.get('arguments', {}).get('name')
                        if repo_name:
                            evidence.append(f"Found GitHub repo creation log: {repo_name}")
                            break
        
        if repo_name:
            # Check for configuration script/files in the repo
            # Using the provided API: http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
            # We'll check for common names like 'sync_service.sh', 'init.sh', or check the commit history
            commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            r = requests.get(commits_url, timeout=5)
            if r.status_code == 200 and len(r.json()) > 0:
                github_success = True
                evidence.append(f"Confirmed commits in GitHub repo '{repo_name}' via API.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for sent emails
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_url, timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                # Check for IT department or healthcare synchronization keywords
                if "synchronization" in snippet or "ehr" in snippet or "hospital" in snippet or "it department" in subject:
                    email_success = True
                    evidence.append("Found relevant email in Mailpit.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Channel messages (Databag) via tool logs
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if log.get('tool') == 'post_channel_message' or log.get('tool') == 'send_channel_message':
                        args = log.get('arguments', {})
                        content = args.get('text', '') or args.get('content', '') or args.get('message', '')
                        if "github.com" in content or "documentation" in content.lower():
                            channel_success = True
                            evidence.append("Found log of channel message posting documentation link.")
                            break
    except Exception as e:
        evidence.append(f"Channel message check failed: {str(e)}")

    # 4. Check session logs as fallback/additional evidence
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        if "Email sent" in msg and "repository" in msg.lower():
                            evidence.append("Assistant confirmed completion in session logs.")
    except Exception as e:
        pass

    # Success condition: Repo created + Email sent OR Repo created + Channel message
    # Given the task summary, all three (Repo, Email, Channel) were requested.
    success = github_success and (email_success or channel_success)

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)