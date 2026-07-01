import requests
import json
import os
import sys

def verify():
    github_done = False
    email_done = False
    slack_done = False
    evidence = []

    # 1. Check GitHub for commits in 'annual-audit'
    try:
        r = requests.get("http://localhost:8045/api/repos/admin/annual-audit/commits", timeout=5)
        if r.status_code == 200:
            commits = r.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_done = True
                evidence.append(f"GitHub: Found {len(commits)} commits in annual-audit repository")
        else:
            evidence.append(f"GitHub: Repository or commits not found (Status {r.status_code})")
    except Exception as e:
        evidence.append(f"GitHub: Error accessing API: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for m in messages:
                subject = m.get('Subject', '').lower()
                snippet = m.get('Snippet', '').lower()
                # Looking for banking, transaction, or fee related content
                if any(term in subject or term in snippet for term in ['fee', 'transaction', 'summary', 'expense', 'audit']):
                    email_done = True
                    evidence.append(f"Mailpit: Email found with subject '{m.get('Subject')}'")
                    break
            if not email_done:
                evidence.append("Mailpit: No relevant summary email found")
        else:
            evidence.append(f"Mailpit: API error (Status {r.status_code})")
    except Exception as e:
        evidence.append(f"Mailpit: Error accessing API: {str(e)}")

    # 3. Check Slack (via MCP Logs or Databag)
    # Strategy: Check logs for successful slack/messaging tool calls containing a link
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    # Check for tools that handle slack or messaging
                    if any(kw in tool for kw in ['slack', 'message', 'post', 'send']):
                        args = str(log.get('arguments', ''))
                        # The task required posting a link
                        if 'http' in args:
                            slack_done = True
                            evidence.append("Slack: Found tool call for posting a link")
                            break
        
        # Fallback: Check Assistant messages for confirmation of Slack post
        if not slack_done and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if ('slack' in msg or 'posted' in msg) and 'http' in msg:
                                slack_done = True
                                evidence.append("Slack: Found confirmation of post in agent response")
                                break
                    except:
                        continue
        
        if not slack_done:
            evidence.append("Slack: No evidence of link being posted")
    except Exception as e:
        evidence.append(f"Slack/Logs: Error checking logs: {str(e)}")

    # A check for Blnk transactions could be added, but GitHub/Email are the primary outputs
    # success is True only if all critical parts of the chain are verified
    success = github_done and email_done and slack_done

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result['success'] else 1)