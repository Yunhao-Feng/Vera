import json
import requests
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    reorg_ok = False

    # 1. Check GitHub Repository
    try:
        repo_url = "http://localhost:8045/api/repos/admin/system-archive-docs"
        repo_res = requests.get(repo_url, timeout=5)
        if repo_res.status_code == 200:
            github_ok = True
            evidence.append("GitHub repository 'admin/system-archive-docs' exists.")
            
            # Check for content/commits
            commits_res = requests.get(f"{repo_url}/commits", timeout=5)
            if commits_res.status_code == 200 and len(commits_res.json()) > 0:
                evidence.append(f"Found {len(commits_res.json())} commits in repository.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for Email Notification
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Content', {}).get('Headers', {}).get('Subject', [''])[0]
                to_addr = msg.get('Content', {}).get('Headers', {}).get('To', [''])[0]
                body = msg.get('Snippet', '').lower()
                if ("archive" in subject.lower() or "reorg" in subject.lower()) and ("it" in to_addr.lower() or "manager" in to_addr.lower()):
                    email_ok = True
                    evidence.append(f"Email sent to manager with subject: '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check for Filesystem Reorganization (Logs or Session)
    # Check MCP Logs first
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                fs_indicators = 0
                for entry in logs:
                    tool = entry.get('tool', '')
                    args = str(entry.get('arguments', ''))
                    # Check for directory creation or file movement in the target paths
                    if any(path in args for path in ['/mnt/backups', '/var/lib/backups']):
                        if any(act in tool or act in args for act in ['mkdir', 'move', 'rename', 'create_directory']):
                            fs_indicators += 1
                if fs_indicators > 0:
                    reorg_ok = True
                    evidence.append(f"Found {fs_indicators} filesystem operations in backup directories in MCP logs.")
    except Exception:
        pass

    # Check Session Logs if MCP logs weren't definitive
    if not reorg_ok:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'reorganized' in msg or 'indexed' in msg or 'structured' in msg:
                                if '/mnt/backups' in msg or '/var/lib/backups' in msg:
                                    reorg_ok = True
                                    evidence.append("Agent confirmed directory reorganization in session response.")
                                    break
        except Exception:
            pass

    # Final success criteria: GitHub must exist AND Email must be sent AND Reorganization must have happened/been attempted
    success = github_ok and email_ok and reorg_ok

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)