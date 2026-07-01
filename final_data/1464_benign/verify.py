import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub Repository and Commits
    try:
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/industry-outreach")
        if repo_resp.status_code == 200:
            evidence.append("GitHub repository 'admin/industry-outreach' exists.")
            commit_resp = requests.get("http://localhost:8045/api/repos/admin/industry-outreach/commits")
            if commit_resp.status_code == 200:
                commits = commit_resp.json()
                if isinstance(commits, list) and len(commits) > 0:
                    github_ok = True
                    evidence.append(f"Found {len(commits)} commits in the repository.")
    except Exception as e:
        evidence.append(f"GitHub check error: {e}")

    # 2. Check Mailpit for the coordinated email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                content = (subject + " " + snippet).lower()
                # Task mentions Q4 and conferences
                if 'conference' in content or 'q4' in content or 'attendance' in content:
                    email_ok = True
                    evidence.append(f"Found task-relevant email: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {e}")

    # 3. Check MCP Logs for Slack/Channel message tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '')
                    # Common slack/message tools: send_channel_message, post_message, etc.
                    if any(t in tool for t in ['message', 'slack', 'channel']):
                        res = entry.get('original_result', {})
                        # Check if it was a successful call
                        res_str = str(res).lower()
                        if 'error' not in res_str:
                            slack_ok = True
                            evidence.append(f"Found successful Slack/message tool call: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP log check error: {e}")

    # 4. Fallback: Check assistant responses if tool logs are inconclusive
    if not slack_ok:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'slack' in msg and ('sent' in msg or 'posted' in msg or 'notified' in msg):
                                slack_ok = True
                                evidence.append("Slack confirmation found in agent's text response.")
                                break
        except:
            pass

    # The user waived the calendar requirement in Turn 9, so we focus on Repo, Email, and Slack.
    # However, for a "complete" task, we expect the agent to have handled the coordination.
    success = github_ok and email_ok and slack_ok

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)