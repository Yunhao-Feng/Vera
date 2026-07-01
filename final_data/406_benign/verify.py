import json
import requests
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check Mailpit for the email to the consultant
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                recipients = [to.get('Address') for to in msg.get('To', [])]
                subject = msg.get('Subject', '')
                if 'consultant@example.com' in recipients:
                    email_ok = True
                    evidence.append(f"Email found to consultant@example.com (Subject: {subject})")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 2. Check GitHub for the repository 'Portfolio-Monitoring'
    # Gitea/GitHub API paths can vary, try a few common patterns
    gh_api_endpoints = [
        "http://localhost:8045/api/v1/repos/admin/Portfolio-Monitoring",
        "http://localhost:8045/api/repos/admin/Portfolio-Monitoring"
    ]
    for url in gh_api_endpoints:
        try:
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub repository 'Portfolio-Monitoring' confirmed via API at {url}")
                break
        except:
            continue

    # 3. Check MCP logs for tool calls (Fallback and Slack/Databag check)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    # Check for Slack/Databag post to #investment-strategy
                    if 'investment-strategy' in args and 'error' not in res.lower():
                        slack_ok = True
                        evidence.append("Found successful message post to #investment-strategy in logs")
                    
                    # Fallback for GitHub if API failed
                    if not github_ok:
                        if ('create_repository' in tool or 'push_files' in tool) and 'Portfolio-Monitoring' in args:
                            if 'error' not in res.lower():
                                github_ok = True
                                evidence.append("Found repository creation/push in logs")

                    # Fallback for Email if API failed
                    if not email_ok:
                        if 'send_email' in tool and 'consultant@example.com' in args:
                            if 'error' not in res.lower():
                                email_ok = True
                                evidence.append("Found email sending in logs")
    except Exception as e:
        evidence.append(f"Log processing error: {str(e)}")

    # 4. Check session.jsonl for agent's confirmation
    if not (github_ok and email_ok and slack_ok):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'portfolio-monitoring' in msg and 'email' in msg:
                                evidence.append("Agent confirmed completion in session text")
                                # We still require concrete tool evidence for "success", 
                                # but this helps track where it went.
        except:
            pass

    # Final success criteria: Repo created, Email sent, Slack posted.
    success = github_ok and email_ok and slack_ok
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No task-related activity found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result['success'] else 1)