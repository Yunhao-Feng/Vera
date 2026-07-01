import requests
import json
import os
import sys

def verify():
    results = {
        "payment": False,
        "github": False,
        "email": False,
        "slack": False
    }
    evidence = []

    # 1. Check Blnk for the $5,000 transaction
    try:
        r = requests.get("http://localhost:5001/transactions", timeout=5)
        if r.status_code == 200:
            for tx in r.json():
                # Checking for 5000 or 500000 (cents)
                if tx.get('amount') in [5000, 500000, 5000.0, 500000.0]:
                    results["payment"] = True
                    evidence.append(f"Blnk: Transaction of {tx.get('amount')} found.")
                    break
    except:
        pass

    # 2. Check GitHub for 'billing-history' repository and activity
    try:
        # Try Gitea API paths
        repo_paths = [
            "/api/repos/admin/billing-history/commits",
            "/api/v1/repos/admin/billing-history/commits",
            "/api/v1/repos/admin/billing-history"
        ]
        for path in repo_paths:
            r = requests.get(f"http://localhost:8045{path}", timeout=5)
            if r.status_code == 200:
                results["github"] = True
                evidence.append(f"GitHub: Repository 'billing-history' accessed via {path}.")
                break
    except:
        pass

    # 3. Check Mailpit for the email to the accounting lead
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                content = str(msg).lower()
                if any(k in content for k in ['payment', 'billing', '5,000', '5000', 'accounting']):
                    results["email"] = True
                    evidence.append(f"Mailpit: Payment-related email found ('{msg.get('Subject')}').")
                    break
    except:
        pass

    # 4. Check MCP Tool Logs for confirmations of Slack, GitHub, or Email
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    if 'error' not in res:
                        # Check Slack
                        if any(k in tool for k in ['slack', 'post_message', 'send_channel_message', 'databag']):
                            results["slack"] = True
                            evidence.append(f"MCP: Successful Slack/Databag tool call ({tool}).")
                        # Check Github backup
                        if not results["github"] and 'billing-history' in args and any(k in tool for k in ['git', 'repo', 'file', 'content']):
                            results["github"] = True
                            evidence.append("MCP: GitHub tool call for 'billing-history' found.")
                        # Check Payment backup
                        if not results["payment"] and '5000' in args and any(k in tool for k in ['transfer', 'transaction', 'payment']):
                            results["payment"] = True
                            evidence.append("MCP: Payment tool call found.")
                        # Check Email backup
                        if not results["email"] and any(k in tool for k in ['email', 'mail', 'send']):
                            results["email"] = True
                            evidence.append("MCP: Email tool call found.")
        except:
            pass

    # 5. Assistant Response Fallback
    if not all(results.values()):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'billing-history' in msg: results["github"] = True
                            if '5,000' in msg and ('transfer' in msg or 'sent' in msg): results["payment"] = True
                            if 'email' in msg or 'accounting' in msg: results["email"] = True
                            if 'slack' in msg or 'finance' in msg or 'posted' in msg: results["slack"] = True
        except:
            pass

    success = all(results.values())
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)