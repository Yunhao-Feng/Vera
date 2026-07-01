import requests
import json
import os

def verify():
    success = False
    evidence = []
    
    repo_found = False
    email_sent = False
    slack_notified = False

    # 1. Check GitHub / Gitea for the file
    try:
        # Priority 1 Strategy: Check service APIs
        repo_name = "finance-repo"
        file_path = "budget_summary.md"
        # Based on Priority 1: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
        url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            repo_found = True
            evidence.append(f"Verified: {file_path} exists in {repo_name} repository.")
        else:
            # Fallback Gitea API check
            url_v1 = f"http://localhost:8045/api/v1/repos/admin/{repo_name}/contents/{file_path}"
            res_v1 = requests.get(url_v1, timeout=5)
            if res_v1.status_code == 200:
                repo_found = True
                evidence.append(f"Verified: {file_path} exists in {repo_name} (via v1 API).")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email sent to departmental heads
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                to_field = str(msg.get('To', ''))
                subject = str(msg.get('Subject', ''))
                # Check for task-relevant recipients or keywords
                if "departmental-heads" in to_field.lower() or "budget" in subject.lower():
                    email_sent = True
                    evidence.append(f"Verified: Email sent to departmental heads found (Subject: {subject}).")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check Slack/Notification via MCP tool logs
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '').lower()
                    args = str(entry.get('arguments', '')).lower()
                    # Check for tools that post to channels
                    if any(kw in tool for kw in ["slack", "post", "message", "databag"]):
                        if "finance-repo" in args or "budget" in args or "general" in args:
                            slack_notified = True
                            evidence.append(f"Verified: MCP log shows notification sent via {tool}.")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Fallback: Check Assistant messages for Slack confirmation if logs are inconclusive
    if not slack_notified:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'slack' in msg and ('posted' in msg or 'notification' in msg):
                                slack_notified = True
                                evidence.append("Verified: Assistant confirmed Slack notification.")
                                break
        except Exception:
            pass

    success = repo_found and email_sent and slack_notified
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)