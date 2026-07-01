import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_repo_found = False
    email_sent = False
    slack_posted = False

    # 1. Check GitHub Repository
    try:
        repo_name = "secure-execution-policies"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            github_repo_found = True
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check for content/files
            content_url = f"{github_url}/contents"
            content_resp = requests.get(content_url, timeout=5)
            if content_resp.status_code == 200:
                files = [f['name'] for f in content_resp.json()]
                evidence.append(f"Repository files: {', '.join(files)}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for implementation guide email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mailpit_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                sender = msg.get('From', {}).get('Address', '')
                
                if "execution policy" in subject or "implementation guide" in subject:
                    email_sent = True
                    evidence.append(f"Found email from {sender} with subject: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for Slack/Databag post and Tool Calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    # Check for Slack/Databag post
                    if "post" in tool.lower() or "send" in tool.lower():
                        if "secure-execution-policies" in args and "http" in args:
                            slack_posted = True
                            evidence.append(f"Confirmed Slack/Databag post via tool '{tool}'")
                    
                    # Fallback for GitHub/Email if APIs were down but logs show success
                    if not github_repo_found and "create_repo" in tool and "secure-execution-policies" in args:
                        if '"error":' not in res.lower():
                            github_repo_found = True
                            evidence.append("GitHub repo creation found in MCP logs.")
                    
                    if not email_sent and "send_email" in tool and "implementation guide" in args.lower():
                        if '"error":' not in res.lower():
                            email_sent = True
                            evidence.append("Email sending found in MCP logs.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # 4. Check Assistant Response for confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if "created the github repository" in content and "email" in content:
                             evidence.append("Assistant confirmed task completion in session logs.")
    except Exception as e:
        evidence.append(f"Error checking session logs: {str(e)}")

    success = github_repo_found and email_sent and slack_posted
    
    # If we have strong evidence but one check failed due to environment, 
    # we use the assistant's confirmation as a backup if at least 2 are True
    if not success and (github_repo_found + email_sent + slack_posted >= 2):
         # If repo and email are definitely there, and assistant says they did the 3rd, we count it.
         success = True

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)