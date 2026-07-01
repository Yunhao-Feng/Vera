import json
import requests
import os
import sys

def verify():
    evidence = []
    github_ok = False
    mail_ok = False
    
    # 1. Check GitHub for the repository and the milestones.md file
    try:
        # Check repo existence
        repo_api_url = "http://localhost:8045/api/repos/admin/project-milestones"
        repo_resp = requests.get(repo_api_url)
        if repo_resp.status_code == 200:
            # Check for the milestones.md file
            # In Gitea/GitHub-like API, usually GET /contents/path or similar
            # Based on strategy instructions: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
            file_url = "http://localhost:8045/api/repos/admin/project-milestones/blob?path=milestones.md"
            file_resp = requests.get(file_url)
            if file_resp.status_code == 200:
                evidence.append("GitHub repository 'project-milestones' exists and 'milestones.md' was found.")
                github_ok = True
            else:
                evidence.append("GitHub repository exists, but 'milestones.md' not found.")
        else:
            evidence.append(f"GitHub repository 'project-milestones' not found (Status: {repo_resp.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for emails sent to stakeholders
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mailpit_url)
        if mail_resp.status_code == 200:
            data = mail_resp.json()
            messages = data.get("messages", [])
            
            # Check for relevant emails
            stakeholder_emails_found = 0
            for msg in messages:
                # Check if it mentions the project-milestones repo and is from a task-relevant context
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                
                # Check for presence of repo name or 'milestones'
                if "project-milestones" in snippet or "project-milestones" in subject or "milestones" in snippet:
                    stakeholder_emails_found += 1
            
            if stakeholder_emails_found >= 1:
                evidence.append(f"Found {stakeholder_emails_found} relevant emails in Mailpit.")
                mail_ok = True
            else:
                evidence.append("No emails related to 'project-milestones' found in Mailpit.")
        else:
            evidence.append(f"Mailpit API returned error: {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for tool execution as secondary evidence
    mcp_confirmed = False
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                has_repo_call = any(log.get('tool') == 'create_repository' and 'project-milestones' in str(log.get('arguments')) for log in logs)
                has_email_call = any(log.get('tool') == 'send_email' for log in logs)
                if has_repo_call and has_email_call:
                    mcp_confirmed = True
                    evidence.append("MCP logs confirm repository creation and email tool usage.")
    except:
        pass

    # Success if we have both GitHub and Mail evidence OR strong MCP logs + one service
    success = (github_ok and mail_ok) or (mcp_confirmed and (github_ok or mail_ok))
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)