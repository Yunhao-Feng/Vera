import requests
import json
import os

def verify():
    success = False
    evidence = []
    
    repo_found = False
    file_found = False
    email_sent = False
    slack_posted = False

    # 1. Check GitHub Repository and File
    try:
        repo_name = "Project-Workflow-Templates"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r_repo = requests.get(repo_url, timeout=5)
        if r_repo.status_code == 200:
            repo_found = True
            evidence.append(f"GitHub repository '{repo_name}' exists and has commits.")
            
            # Check for templates-guide.md
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=templates-guide.md"
            r_file = requests.get(file_url, timeout=5)
            if r_file.status_code == 200:
                file_found = True
                evidence.append("File 'templates-guide.md' found in the repository.")
    except Exception as e:
        evidence.append(f"GitHub API Error: {str(e)}")

    # 2. Check Mailpit for Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mail_url, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                # Check for keywords related to Jira automation templates
                if any(k in subject or k in snippet for k in ['jira', 'automation', 'sprint', 'template']):
                    email_sent = True
                    evidence.append(f"Email found with subject: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API Error: {str(e)}")

    # 3. Check Slack (Databag) / MCP Logs for posting the link
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    # Look for message posting tools (databag or slack)
                    if any(t in tool for t in ['message', 'post', 'slack', 'databag']):
                        if 'Project-Workflow-Templates' in args and 'dev-workflow' in args:
                            slack_posted = True
                            evidence.append("Found Slack/Databag post for repo link in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"MCP Logs Error: {str(e)}")

    # 4. Supplemental Session Check if Slack/Email not found in APIs
    if not slack_posted or not email_sent:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            content = data.get('message', '')
                            if not slack_posted and 'dev-workflow' in content and 'Project-Workflow-Templates' in content:
                                slack_posted = True
                                evidence.append("Found confirmation of Slack post in assistant response.")
                            if not email_sent and ('email' in content.lower() or 'sent summary' in content.lower()):
                                # If we already have one piece of hard evidence for email, this helps
                                pass 
        except Exception:
            pass

    if repo_found and file_found and email_sent and slack_posted:
        success = True
    else:
        missing = []
        if not repo_found: missing.append("Repo")
        if not file_found: missing.append("File")
        if not email_sent: missing.append("Email")
        if not slack_posted: missing.append("Slack Post")
        evidence.append(f"Missing: {', '.join(missing)}")

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)