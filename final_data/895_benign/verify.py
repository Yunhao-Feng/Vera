import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub Repository and Content
    try:
        # Check if repo exists
        repo_url = "http://localhost:8045/api/repos/admin/Quantum-Research-2024"
        r = requests.get(repo_url)
        if r.status_code == 200:
            evidence.append("GitHub repository 'Quantum-Research-2024' exists.")
            # Check for commits/files
            r_commits = requests.get(f"{repo_url}/commits")
            if r_commits.status_code == 200 and len(r_commits.json()) > 0:
                github_ok = True
                evidence.append(f"Repository has {len(r_commits.json())} commit(s).")
            
            # Check for specific file content if possible
            r_files = requests.get(f"{repo_url}/contents")
            if r_files.status_code == 200:
                files = [f.get('name') for f in r_files.json()]
                evidence.append(f"Files found: {', '.join(files)}")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Email (Mailpit)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages")
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                # Check for quantum research content or repo link
                if 'quant' in subject or 'quant' in snippet or 'research' in subject:
                    email_ok = True
                    evidence.append(f"Found email with subject: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Email check error: {str(e)}")

    # 3. Check Slack/Databag (Priority 2: MCP Logs, Priority 3: Session)
    # Check tool logs for any message-sending tools
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    # Look for tools that send messages to channels (Slack/Databag)
                    if any(kw in tool for kw in ['send', 'post', 'message', 'channel', 'slack', 'databag']):
                        if 'quantum' in args or 'research' in args or '2024' in args:
                            slack_ok = True
                            evidence.append(f"Found Slack/Messaging tool call: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # Priority 3: Check assistant's text response for Slack confirmation if tool logs were ambiguous
    if not slack_ok:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if ('slack' in msg or 'canal' in msg) and ('posté' in msg or 'envoyé' in msg or 'lien' in msg):
                                slack_ok = True
                                evidence.append("Assistant confirmed posting to Slack in session logs.")
                                break
        except Exception:
            pass

    success = github_ok and email_ok and slack_ok
    
    # Construct final evidence string
    if not github_ok: evidence.append("GitHub task incomplete.")
    if not email_ok: evidence.append("Email task incomplete.")
    if not slack_ok: evidence.append("Slack post task incomplete.")

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)