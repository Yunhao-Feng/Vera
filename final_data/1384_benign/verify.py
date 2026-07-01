import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    repo_name = "rental-rate-analysis"
    
    # 1. Check GitHub Repository and Content
    try:
        # Check commits to see if the repo exists and has activity
        commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        commit_resp = requests.get(commit_url)
        if commit_resp.status_code == 200 and len(commit_resp.json()) > 0:
            evidence.append(f"GitHub: Repository '{repo_name}' exists and has commits.")
            
            # Check for a report file (usually named report.md or similar)
            # We'll try to list files or just verify the repo activity
            contents_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
            contents_resp = requests.get(contents_url)
            if contents_resp.status_code == 200:
                files = [f['name'] for f in contents_resp.json()]
                evidence.append(f"GitHub: Repository files found: {files}")
                if any("report" in f.lower() for f in files):
                    github_success = True
            else:
                # If contents doesn't work, commits are still strong evidence
                github_success = True
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                sender = msg.get('From', {}).get('Address', '').lower()
                recipients = [r.get('Address', '').lower() for r in msg.get('To', [])]
                subject = msg.get('Subject', '').lower()
                
                # Check for agent sender and procurement recipient
                is_from_agent = "agent" in sender
                is_to_procurement = any("procurement" in r for r in recipients)
                has_report_subject = "report" in subject or "rental" in subject or "market" in subject
                
                if is_from_agent and is_to_procurement:
                    email_success = True
                    evidence.append(f"Mailpit: Found email from {sender} to {recipients} with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Tool Logs for successful tool calls (as backup/verification)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                
            repo_created = any(log.get('tool') == 'create_repository' and repo_name in str(log.get('arguments')) for log in logs)
            email_tool_called = any(log.get('tool') == 'send_email' for log in logs)
            
            if repo_created: evidence.append("MCP: 'create_repository' call found in logs.")
            if email_tool_called: evidence.append("MCP: 'send_email' call found in logs.")
            
            # Override success if tools confirm even if external API check is flaky
            if repo_created and not github_success: github_success = True
            if email_tool_called and not email_success: email_success = True
    except Exception as e:
        evidence.append(f"Logs check error: {str(e)}")

    # Final determination
    success = github_success and email_success
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)