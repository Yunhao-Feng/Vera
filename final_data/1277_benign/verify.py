import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    slack_success = False

    # 1. Check GitHub for the repository and report
    try:
        repo_name = "official-documentation"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                github_success = True
                evidence.append(f"GitHub repository '{repo_name}' exists with commits.")
            else:
                evidence.append(f"GitHub repository '{repo_name}' exists but has no commits.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the architecture summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            found_email = False
            for msg in messages:
                subject = msg.get('Snippet', '').lower() + msg.get('Subject', '').lower()
                if "architecture" in subject or "schema" in subject or "summary" in subject:
                    found_email = True
                    email_success = True
                    evidence.append(f"Found email with subject: {msg.get('Subject')}")
                    break
            if not found_email:
                evidence.append("No architecture-related email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check Databag (Slack) via MCP Logs
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    result = str(log.get('original_result', ''))
                    
                    # Look for message posting to Slack/Databag
                    if any(x in tool.lower() for x in ['slack', 'databag', 'message', 'post']):
                        if 'official-documentation' in args or 'repo' in args or 'http' in args:
                            if "error" not in result.lower():
                                slack_success = True
                                evidence.append(f"Found successful Slack/Databag tool call: {tool}")
                                break
            if not slack_success:
                evidence.append("No successful Slack/Databag message found in logs.")
        else:
            evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # Overall success criteria
    success = github_success and email_success and slack_success
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)