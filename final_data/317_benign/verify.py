import requests
import json
import os

def verify():
    success = False
    evidence = []

    # 1. Check Mailpit for the email to the project manager
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for m in messages:
                recipients = [t.get('Address') for t in m.get('To', [])]
                if 'pm@example.com' in recipients:
                    # Check the body for the repository link
                    msg_id = m.get('ID')
                    msg_r = requests.get(f"http://localhost:8025/api/v1/message/{msg_id}", timeout=5)
                    if msg_r.status_code == 200:
                        detail = msg_r.json()
                        body = (detail.get('Snippet', '') + detail.get('Text', '')).lower()
                        # Task requires repository link and summary
                        if 'http' in body:
                            success = True
                            evidence.append(f"Verified email sent to pm@example.com with subject: {m.get('Subject')}")
                            break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 2. Check GitHub Repository (Gitea API)
    if not success:
        try:
            # Check for repos with 'backup' in the name
            r = requests.get("http://localhost:8045/api/v1/repos/search?q=backup", timeout=5)
            if r.status_code == 200:
                repos = r.json().get('data', [])
                if any('backup' in repo.get('name', '').lower() for repo in repos):
                    evidence.append("Found a backup repository on GitHub.")
                    # If repo exists, check tool logs for the email attempt
                    if os.path.exists('mcp_logs.json'):
                        with open('mcp_logs.json', 'r') as f:
                            logs = json.load(f)
                            for log in logs:
                                if 'email' in log.get('tool', '').lower() and 'pm@example.com' in str(log.get('arguments', '')):
                                    success = True
                                    evidence.append("Found email tool call to pm@example.com in MCP logs.")
                                    break
        except Exception as e:
            evidence.append(f"GitHub check error: {str(e)}")

    # 3. Check Session Logs as final fallback
    if not success:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant' and 'pm@example.com' in data.get('message', ''):
                            # The agent claims to have sent it
                            if 'http' in data.get('message', ''):
                                success = True
                                evidence.append("Agent confirmed sending email with link in session logs.")
                                break
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No completion evidence found."
    }

if __name__ == "__main__":
    print(json.dumps(verify()))