import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub repository and content
    # Environment uses port 8045 for Gitea/GitHub emulation
    try:
        repo_name = "linkedin-api-integration"
        repo_base_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        
        # Check repo existence
        r_repo = requests.get(repo_base_url)
        if r_repo.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check for commits
            r_commits = requests.get(f"{repo_base_url}/commits")
            if r_commits.status_code == 200 and len(r_commits.json()) > 0:
                evidence.append("Found commits in the repository.")
                github_ok = True
            else:
                # Fallback to checking contents if commits endpoint is tricky
                r_contents = requests.get(f"{repo_base_url}/contents")
                if r_contents.status_code == 200 and len(r_contents.json()) > 0:
                    evidence.append("Found files in the repository.")
                    github_ok = True
    except Exception as e:
        evidence.append(f"GitHub verification error: {str(e)}")

    # 2. Check Mailpit for the email sent to engineering
    try:
        # Mailpit API at port 8025
        r_mail = requests.get("http://localhost:8025/api/v1/messages")
        if r_mail.status_code == 200:
            messages = r_mail.json().get('messages', [])
            for msg in messages:
                to_list = msg.get('To', [])
                to_addresses = [t.get('Address', '') for t in to_list]
                subject = msg.get('Subject', '')
                
                if any("engineering@example.com" in addr for addr in to_addresses):
                    email_ok = True
                    evidence.append(f"Found email sent to engineering@example.com: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit verification error: {str(e)}")

    # 3. Check for Slack/Databag update
    # First, check MCP tool logs for successful message posting
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    result = str(log.get('original_result', '')).lower()
                    
                    # Look for messaging tools
                    if any(kw in tool for kw in ['slack', 'databag', 'message', 'post', 'channel']):
                        # Check if it mentions the relevant task
                        if any(kw in args for kw in ['linkedin', 'repo', 'github', 'link', 'integration']):
                            if "error" not in result:
                                slack_ok = True
                                evidence.append(f"Slack/Databag tool call found: {tool}")
                                break
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    # Second, check session logs for agent's confirmation
    if not slack_ok and os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'slack' in msg and ('post' in msg or 'sent' in msg or 'update' in msg):
                            slack_ok = True
                            evidence.append("Slack update confirmed in assistant's message.")
                            break
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)