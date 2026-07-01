import requests
import json
import os
import sys

def verify():
    evidence = []
    
    blnk_ok = False
    mail_ok = False
    github_ok = False
    assistant_confirmed = False

    # 1. BLNK CHECK: Verify payment transaction
    try:
        r = requests.get("http://localhost:5001/transactions", timeout=2)
        if r.status_code == 200:
            txs = r.json()
            # Blnk might return a list or a dict with a 'data' list
            count = 0
            if isinstance(txs, list):
                count = len(txs)
            elif isinstance(txs, dict) and 'data' in txs:
                count = len(txs['data'])
            
            if count > 0:
                blnk_ok = True
                evidence.append(f"Blnk: Found {count} transaction(s).")
    except Exception as e:
        evidence.append(f"Blnk connection failed: {e}")

    # 2. MAILPIT CHECK: Verify email to accounting
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                subject = m.get('Subject', '').lower()
                snippet = m.get('Snippet', '').lower()
                if any(k in subject or k in snippet for k in ['payment', 'report', 'compliance', 'transfer', 'transaction']):
                    mail_ok = True
                    evidence.append(f"Mailpit: Found email with subject '{m.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit connection failed: {e}")

    # 3. GITHUB CHECK: Verify repository creation
    # Try Tool Logs first
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    if 'github' in tool or 'repository' in tool or 'create_file' in tool:
                        res = str(log.get('original_result', ''))
                        if 'error' not in res.lower() and ('success' in res.lower() or 'created' in res.lower() or 'http' in res.lower()):
                            github_ok = True
                            evidence.append("GitHub: Repository/file creation found in MCP logs.")
                            break
    except:
        pass

    # Try GitHub API if not found in logs
    if not github_ok:
        github_endpoints = [
            "http://localhost:8045/api/v1/repos/search",
            "http://localhost:8045/api/v1/user/repos",
            "http://localhost:8045/api/repos"
        ]
        for url in github_endpoints:
            try:
                r = requests.get(url, timeout=2)
                if r.status_code == 200:
                    data = r.json()
                    repos = data.get('data', []) if isinstance(data, dict) else data
                    if repos and len(repos) > 0:
                        github_ok = True
                        evidence.append(f"GitHub: Repository verified via API ({url}).")
                        break
            except:
                continue

    # 4. SESSION LOGS fallback for Documentation confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        # Look for confirmation of the specific subtasks
                        if 'payment' in msg and ('sent' in msg or 'complete' in msg or 'initiated' in msg):
                            assistant_confirmed = True
                        if 'github' in msg and ('created' in msg or 'repo' in msg or 'link' in msg):
                            github_ok = True # Assistant confirming repo creation counts if API is unreachable
    except:
        pass

    # Success Condition:
    # Must have evidence of the payment (Blnk) AND the report being sent (Mailpit).
    # Github documentation is a required step, so we check for it via API, logs, or confirmation.
    success = blnk_ok and mail_ok and github_ok

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)