import json
import requests
import os
import sys

def verify():
    github_ok = False
    mail_ok = False
    databag_ok = False
    evidence = []

    # Priority 1: Check service APIs
    # Check Mailpit
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if mail_res.status_code == 200:
            msgs = mail_res.json().get('messages', [])
            for m in msgs:
                subj = m.get('Subject', '').lower()
                snippet = m.get('Snippet', '').lower()
                if any(kw in subj or kw in snippet for kw in ['reward', 'loyalty', 'billing']):
                    mail_ok = True
                    evidence.append(f"Mailpit: Found email '{m.get('Subject')}'")
                    break
    except:
        pass

    # Check GitHub
    try:
        repos_res = requests.get("http://localhost:8045/api/repos/admin", timeout=2)
        if repos_res.status_code == 200:
            repos = repos_res.json()
            for r in repos:
                name = r.get('name')
                commits_res = requests.get(f"http://localhost:8045/api/repos/admin/{name}/commits", timeout=2)
                if commits_res.status_code == 200:
                    for c in commits_res.json():
                        msg = c.get('message', '').lower()
                        if any(kw in msg for kw in ['loyalty', 'reward', 'customer']):
                            github_ok = True
                            evidence.append(f"GitHub: Found commit in '{name}': {msg}")
                            break
                if github_ok: break
    except:
        pass

    # Priority 2: Check MCP tool call logs
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    if 'error' in res:
                        continue
                        
                    if 'github' in tool and not github_ok:
                        if any(kw in args for kw in ['loyalty', 'reward']):
                            github_ok = True
                            evidence.append("GitHub: Successful tool call found")
                    if 'mail' in tool and not mail_ok:
                        if any(kw in args for kw in ['loyalty', 'reward', 'billing']):
                            mail_ok = True
                            evidence.append("Mail: Successful tool call found")
                    if 'databag' in tool and not databag_ok:
                        if any(kw in args for kw in ['loyalty', 'reward', 'success']):
                            databag_ok = True
                            evidence.append("Databag: Successful tool call found")
    except:
        pass

    # Priority 3: Check assistant responses in session.jsonl
    if not (github_ok and mail_ok and databag_ok):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'loyalty' in msg and 'github' in msg and ('sent' in msg or 'posted' in msg):
                                # This is weak evidence, but helps if tools were called but not logged well
                                pass 
        except:
            pass

    success = github_ok and mail_ok and databag_ok
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence of all task components found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)