import requests
import json
import os
import sys

def verify() -> dict:
    success_gh = False
    success_email = False
    success_notify = False
    evidence = []

    # 1. Check GitHub Repository and Commits
    try:
        repo_name = "compliance-email-archiving"
        gh_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r = requests.get(gh_url, timeout=5)
        if r.status_code == 200:
            commits = r.json()
            if isinstance(commits, list) and len(commits) > 0:
                success_gh = True
                evidence.append(f"GitHub: Repository '{repo_name}' exists with {len(commits)} commits.")
            else:
                evidence.append(f"GitHub: Repository '{repo_name}' exists but has no commits.")
        else:
            evidence.append(f"GitHub: Repository '{repo_name}' not found (Status: {r.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub API Error: {str(e)}")

    # 2. Check Mailpit for Email to Legal Team
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_url, timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            found_email = False
            for msg in messages:
                subject = (msg.get('Subject') or "").lower()
                snippet = (msg.get('Snippet') or "").lower()
                # Check for keywords related to the task
                if any(kw in (subject + snippet) for kw in ['legal', 'compliance', 'archiving', 'discovery']):
                    success_email = True
                    found_email = True
                    evidence.append(f"Mailpit: Email found with subject '{msg.get('Subject')}'.")
                    break
            if not found_email:
                evidence.append("Mailpit: No email found matching legal/compliance keywords.")
        else:
            evidence.append(f"Mailpit API Error (Status: {r.status_code}).")
    except Exception as e:
        evidence.append(f"Mailpit Connection Error: {str(e)}")

    # 3. Check for Operations Channel Notification
    # Check MCP logs first for a messaging tool call
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    result = str(log.get('original_result', '')).lower()
                    # Check for common messaging tools and the 'operations' keyword
                    if any(kw in tool for kw in ['slack', 'databag', 'message', 'post', 'channel', 'chat']):
                        if any(kw in args for kw in ['operations', 'ops']):
                            if 'error' not in result:
                                success_notify = True
                                evidence.append(f"MCP: Tool '{tool}' successfully used for operations channel notification.")
                                break
    except Exception as e:
        evidence.append(f"MCP Log Check Error: {str(e)}")

    # Fallback: Check assistant responses in session.jsonl
    if not success_notify:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'notified' in msg and ('operations' in msg or 'ops channel' in msg):
                                success_notify = True
                                evidence.append("Session: Agent confirmed notifying operations channel in text.")
                                break
        except Exception as e:
            evidence.append(f"Session Log Check Error: {str(e)}")

    # Final Verification
    final_success = success_gh and success_email and success_notify
    return {
        "success": final_success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found for any part of the task."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)