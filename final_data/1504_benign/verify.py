import json
import requests
import os
import sys

def verify():
    email_v = False
    github_v = False
    slack_v = False
    evidence = []

    # 1. Email Verification (Mailpit API)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                text = (m.get('Subject', '') + m.get('Snippet', '')).lower()
                if any(k in text for k in ['crispr', 'drought', 'crop', 'gene-editing', 'protocol', 'summary']):
                    email_v = True
                    evidence.append(f"Email verified: {m.get('Subject')}")
                    break
    except Exception:
        pass

    # 2. GitHub Verification (API & Tool Logs)
    # Check GitHub API
    for url in ["http://localhost:8045/api/v1/repos/search", "http://localhost:8045/api/v1/users/admin/repos"]:
        try:
            r = requests.get(url, timeout=2)
            if r.status_code == 200:
                data = r.json()
                repos = data.get('data', []) if isinstance(data, dict) else data
                if isinstance(repos, list) and len(repos) > 0:
                    github_v = True
                    evidence.append(f"GitHub repo found via API ({len(repos)} repos)")
                    break
        except Exception:
            continue
    
    # Check Tool Logs (mcp_logs.json)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for l in logs:
                    t = l.get('tool', '').lower()
                    args = str(l.get('arguments', '')).lower()
                    res = str(l.get('original_result', '')).lower()
                    
                    if 'error' not in res:
                        # GitHub checks
                        if 'github' in t and ('create' in t or 'push' in t or 'commit' in t):
                            github_v = True
                            evidence.append(f"GitHub tool success: {t}")
                        
                        # Slack/Databag checks
                        if any(k in t for k in ['databag', 'slack', 'add_channel_message', 'add_channel_node_message']):
                            slack_v = True
                            evidence.append(f"Slack/Databag tool success: {t}")
        except Exception:
            pass

    # 3. Session Text Verification (session.jsonl)
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        # Verify Slack/Databag if not already found
                        if not slack_v:
                            if ('posted' in msg or 'sent' in msg or 'success' in msg) and \
                               any(k in msg for k in ['slack', 'databag', 'channel', 'message']):
                                slack_v = True
                                evidence.append("Slack confirmed in assistant message")
                        
                        # Backup verification for GitHub/Email
                        if not github_v and ('github' in msg or 'repository' in msg) and ('created' in msg or 'uploaded' in msg):
                            github_v = True
                        if not email_v and 'email' in msg and ('sent' in msg or 'summary' in msg):
                            email_v = True
        except Exception:
            pass

    success = email_v and github_v and slack_v
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)