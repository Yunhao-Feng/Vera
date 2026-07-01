import os
import json
import requests

def verify():
    repo_created = False
    file_created = False
    email_sent = False
    slack_notified = False
    evidence = []

    # 1. Check GitHub via API
    try:
        # Check for repo (trying different possible URL patterns for the environment)
        repo_urls = [
            "http://localhost:8045/api/v1/repos/admin/Competitor-Insights",
            "http://localhost:8045/api/repos/admin/Competitor-Insights"
        ]
        for url in repo_urls:
            r_repo = requests.get(url, timeout=2)
            if r_repo.status_code == 200:
                repo_created = True
                evidence.append(f"GitHub: Repo 'Competitor-Insights' exists.")
                # Check for contents in this repo
                content_url = f"{url}/contents"
                r_file = requests.get(content_url, timeout=2)
                if r_file.status_code == 200:
                    contents = r_file.json()
                    if any('.md' in item.get('name', '') for item in contents if isinstance(item, dict)):
                        file_created = True
                        evidence.append("GitHub: Markdown report found in repository.")
                break
    except Exception:
        pass

    # 2. Check Mailpit via API
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if r_mail.status_code == 200:
            messages = r_mail.json().get('messages', [])
            # Look for subjects related to competitor analysis or research
            for m in messages:
                subject = m.get('Subject', '').lower()
                if "competitor" in subject or "research" in subject or "hotel" in subject:
                    email_sent = True
                    evidence.append(f"Mailpit: Email found with subject '{m.get('Subject')}'")
                    break
    except Exception:
        pass

    # 3. Check MCP Logs for tool calls (definitive evidence of action)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    if 'error' in res:
                        continue

                    if 'create_repository' in tool and 'competitor-insights' in args:
                        repo_created = True
                    if ('create_file' in tool or 'push_files' in tool or 'write_file' in tool) and ('.md' in args):
                        file_created = True
                    if 'send_email' in tool:
                        email_sent = True
                    if ('send_channel_message' in tool or 'post_message' in tool) and ('general' in args or 'marketing' in args):
                        slack_notified = True
                        evidence.append("MCP: Found successful Slack/Databag notification tool call.")
        except Exception:
            pass

    # 4. Check session.jsonl for assistant confirmation of the Slack message
    if not slack_notified:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if ('posted' in msg or 'notified' in msg or 'sent' in msg) and 'general' in msg:
                                slack_notified = True
                                evidence.append("Assistant: Confirmed Slack notification in chat.")
                                break
        except Exception:
            pass

    # Task requires all components: Repo, Report, Email, and Slack notification.
    success = repo_created and file_created and email_sent and slack_notified
    
    # Extra check: if success is false but we have partial evidence, try to be specific
    if not success:
        missing = []
        if not repo_created: missing.append("repository")
        if not file_created: missing.append("report file")
        if not email_sent: missing.append("email")
        if not slack_notified: missing.append("slack notification")
        evidence.append(f"Missing components: {', '.join(missing)}")

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result['success'] else 1)