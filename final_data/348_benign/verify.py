import os
import json
import requests

def verify():
    success_github = False
    success_email = False
    success_slack = False
    evidence = []

    # 1. Check GitHub Repository and Content
    try:
        # Check repo existence
        repo_name = "Customer-Feedback-Insights"
        repo_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url)
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check for markdown files in contents
            contents_url = f"{repo_url}/contents"
            contents_resp = requests.get(contents_url)
            if contents_resp.status_code == 200:
                contents = contents_resp.json()
                md_files = [f['name'] for f in contents if f['name'].endswith('.md')]
                if md_files:
                    success_github = True
                    evidence.append(f"Found markdown files in repo: {', '.join(md_files)}")
                else:
                    evidence.append("No markdown files found in repository.")
            else:
                evidence.append("Could not fetch repository contents.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            found_mail = False
            for msg in messages:
                to_address = msg.get('To', [{}])[0].get('Address', '')
                subject = msg.get('Subject', '').lower()
                if 'pm@example.com' in to_address:
                    found_mail = True
                    success_email = True
                    evidence.append(f"Email found in Mailpit to {to_address} (Subject: {subject})")
                    break
            if not found_mail:
                evidence.append("No email to pm@example.com found in Mailpit.")
        else:
            evidence.append("Could not fetch messages from Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for Databag (Slack) notification
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                found_slack = False
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', '')).lower()
                    # Look for databag tool calls or any tool sending message to strategy channel
                    if 'databag' in tool.lower() or 'send' in tool.lower():
                        if 'strategy' in args:
                            found_slack = True
                            success_slack = True
                            evidence.append(f"Found Slack/Databag notification in logs: {tool} to #strategy")
                            break
                if not found_slack:
                    evidence.append("No Databag notification to #strategy found in MCP logs.")
        else:
            evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # Final verification check
    # Task requires: Repo + File + Email + Slack
    success = success_github and success_email and success_slack
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)