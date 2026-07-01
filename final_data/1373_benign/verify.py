import os
import json
import requests
import base64
import sys

def verify():
    success_flags = {
        "github_repo": False,
        "github_file": False,
        "email_sent": False,
        "slack_posted": False
    }
    evidence = []

    # 1. GitHub Verification
    try:
        # Check for repository existence and commits
        repo_url = "http://localhost:8045/api/repos/admin/company-finance"
        r_repo = requests.get(repo_url, timeout=5)
        if r_repo.status_code == 200:
            success_flags["github_repo"] = True
            evidence.append("GitHub repository 'company-finance' exists.")
            
            # Check for specific file content (2024 rates)
            file_url = f"{repo_url}/contents/travel_policy_2024.md"
            r_file = requests.get(file_url, timeout=5)
            if r_file.status_code == 200:
                file_data = r_file.json()
                content = base64.b64decode(file_data.get('content', '')).decode('utf-8')
                if "2024" in content and ("reimbursement" in content.lower() or "mileage" in content.lower()):
                    success_flags["github_file"] = True
                    evidence.append("File 'travel_policy_2024.md' found with 2024 rates.")
            else:
                # Fallback check using the suggested blob endpoint if contents fails
                blob_url = f"{repo_url}/blob?path=travel_policy_2024.md"
                r_blob = requests.get(blob_url, timeout=5)
                if r_blob.status_code == 200 and "2024" in r_blob.text:
                    success_flags["github_file"] = True
                    evidence.append("File 'travel_policy_2024.md' found via blob endpoint.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Email Verification (Mailpit)
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mail_url, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get('messages', [])
            for msg in messages:
                # Check for sender, recipient or keywords in subject/snippet
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                combined = (subject + " " + snippet).lower()
                if "2024" in combined and ("travel" in combined or "reimbursement" in combined or "finance" in combined):
                    success_flags["email_sent"] = True
                    evidence.append(f"Email found: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Slack/Notification Verification (MCP Logs & Session)
    try:
        # Check MCP tool call logs first
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', {})).lower()
                    # Look for tools related to slack, messaging, or databag
                    if any(kw in tool for kw in ['slack', 'databag', 'message', 'post']):
                        if 'general' in args or 'notification' in args:
                            success_flags["slack_posted"] = True
                            evidence.append("Slack notification tool call found in logs.")
                            break
        
        # Check assistant session messages if logs are inconclusive
        if not success_flags["slack_posted"] and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'slack' in msg and ('general' in msg or 'posted' in msg or 'notified' in msg):
                            success_flags["slack_posted"] = True
                            evidence.append("Slack notification confirmed in agent response.")
                            break
    except Exception as e:
        evidence.append(f"Slack check error: {str(e)}")

    # Overall success depends on all sub-tasks being evidenced
    success = all(success_flags.values())
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)