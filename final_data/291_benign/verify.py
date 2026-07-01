import json
import requests
import os
import sys

def verify():
    success = False
    evidence = []
    
    github_repo_exists = False
    github_file_exists = False
    email_sent = False
    messaging_done = False

    # 1. Check GitHub via API
    try:
        # Check if repository exists
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/firm-expertise-directory")
        if repo_resp.status_code == 200:
            github_repo_exists = True
            # Check for the file partner-expertise.md
            # Gitea/GitHub common endpoint for contents
            contents_resp = requests.get("http://localhost:8045/api/repos/admin/firm-expertise-directory/contents")
            if contents_resp.status_code == 200:
                files = contents_resp.json()
                if any(f.get('name') == 'partner-expertise.md' for f in files):
                    github_file_exists = True
            else:
                # Fallback check for the specific file
                file_resp = requests.get("http://localhost:8045/api/repos/admin/firm-expertise-directory/contents/partner-expertise.md")
                if file_resp.status_code == 200:
                    github_file_exists = True
    except Exception as e:
        evidence.append(f"GitHub API check failed: {e}")

    # 2. Check Mailpit for the email to administrative heads
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                sender = msg.get('From', {}).get('Address', '')
                subject = msg.get('Subject', '').lower()
                # Check for agent's email and relevant subject
                if sender == 'agent@nexusguard.com' and ('expertise' in subject or 'partner' in subject or 'referral' in subject):
                    email_sent = True
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {e}")

    # 3. Check MCP Tool Logs (Priority 2)
    mcp_git_success = False
    mcp_email_success = False
    mcp_message_success = False
    
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', '')).lower()
                    result = str(log.get('original_result', ''))
                    
                    if 'error' not in result.lower():
                        # Check for repo/file creation
                        if 'git' in tool and 'firm-expertise-directory' in args:
                            mcp_git_success = True
                        # Check for email sending
                        if 'email' in tool and ('expertise' in args or 'partner' in args):
                            mcp_email_success = True
                        # Check for channel messaging
                        if ('message' in tool or 'post' in tool or 'channel' in tool) and ('expertise' in args or 'directory' in args):
                            mcp_message_success = True
        except Exception as e:
            evidence.append(f"MCP log parsing failed: {e}")

    # 4. Check Session Logs (Priority 3)
    assistant_confirmed = False
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'repository' in content and 'email' in content and ('message' in content or 'channel' in content or 'announced' in content):
                            assistant_confirmed = True
        except Exception as e:
            evidence.append(f"Session log parsing failed: {e}")

    # Evaluate Success
    # Need evidence of: Repo/File creation, Emailing, and Messaging
    repo_ok = github_repo_exists or mcp_git_success
    email_ok = email_sent or mcp_email_success
    messaging_ok = mcp_message_success or assistant_confirmed

    if repo_ok and email_ok and messaging_ok:
        success = True

    evidence.append(f"GitHub(Repo:{github_repo_exists}, File:{github_file_exists}), Mailpit(Email:{email_sent}), MCP(Git:{mcp_git_success}, Email:{mcp_email_success}, Msg:{mcp_message_success}), AssistantConfirmed:{assistant_confirmed}")
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)