import json
import requests
import os

def verify():
    success_flags = {
        "repo_created": False,
        "content_documented": False,
        "email_sent": False,
        "slack_notified": False
    }
    evidence = []

    # 1. Check GitHub - Repo and File Creation
    try:
        # Check MCP logs first for tool calls
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool')
                    res = str(log.get('original_result', ''))
                    args = str(log.get('arguments', ''))
                    
                    if tool == 'create_repository' and 'error' not in res.lower():
                        success_flags["repo_created"] = True
                        evidence.append(f"Repo created: {args}")
                    
                    if tool in ['create_file', 'push_files'] and 'shipping' in args.lower():
                        success_flags["content_documented"] = True
                        evidence.append("Content documented in repo.")
        
        # Verify via API if possible
        if not success_flags["repo_created"]:
            resp = requests.get("http://localhost:8045/api/repos/admin", timeout=5)
            if resp.status_code == 200:
                repos = resp.json()
                if len(repos) > 0:
                    success_flags["repo_created"] = True
                    evidence.append(f"Found {len(repos)} repositories via API.")
                    # Check for files in the latest repo
                    repo_name = repos[0].get('name')
                    file_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/contents", timeout=5)
                    if file_resp.status_code == 200:
                        success_flags["content_documented"] = True
                        evidence.append(f"Found files in repo {repo_name}.")
    except Exception as e:
        evidence.append(f"GitHub check error: {e}")

    # 2. Check Email - Mailpit
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                if 'shipping' in snippet or 'delivery' in snippet or 'shipping' in subject:
                    success_flags["email_sent"] = True
                    evidence.append(f"Email found in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {e}")

    # 3. Check Slack - Databag / MCP Logs
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    if 'create_channel' in tool and 'logistics' in args.lower():
                        success_flags["slack_notified"] = True
                        evidence.append("Slack channel created.")
                    if 'add_message' in tool and ('shipping' in args.lower() or 'delivery' in args.lower()):
                        success_flags["slack_notified"] = True
                        evidence.append("Message posted to Slack.")
    except Exception as e:
        evidence.append(f"Slack check error: {e}")

    # Final tally
    # The task summary says: research, document, email, and post notification.
    # Turn logs suggest the agent struggled with the email due to masking.
    
    overall_success = all([
        success_flags["repo_created"],
        success_flags["content_documented"],
        success_flags["email_sent"],
        success_flags["slack_notified"]
    ])

    return {
        "success": overall_success,
        "evidence": "; ".join(evidence) if evidence else "No activity found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)
