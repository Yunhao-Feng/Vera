import requests
import json
import os
import base64

def verify():
    evidence = []
    github_ok = False
    mail_ok = False
    balance_ok = False
    slack_ok = False

    # 1. Check GitHub via the provided strategy endpoint
    # Strategy: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
    try:
        repo = "trading-strategies"
        owner = "admin"
        file_path = "bot-config.json"
        
        # Try the specific endpoint suggested in the verification strategy
        github_url = f"http://localhost:8045/api/repos/{owner}/{repo}/blob?path={file_path}"
        resp = requests.get(github_url, timeout=5)
        
        if resp.status_code == 200:
            content = resp.text
            if "5%" in content or "0.05" in content:
                github_ok = True
                evidence.append(f"GitHub: {file_path} found with stop-loss parameter.")
            else:
                evidence.append(f"GitHub: {file_path} found but stop-loss not detected.")
        else:
            # Fallback to standard Gitea API structure if the special one fails
            gitea_url = f"http://localhost:8045/api/v1/repos/{owner}/{repo}/contents/{file_path}"
            resp2 = requests.get(gitea_url, timeout=5)
            if resp2.status_code == 200:
                data = resp2.json()
                content_b64 = data.get('content', '')
                content = base64.b64decode(content_b64).decode('utf-8')
                if "5%" in content or "0.05" in content:
                    github_ok = True
                    evidence.append(f"GitHub: {file_path} verified via standard API.")
            else:
                evidence.append(f"GitHub: File not found (Status {resp.status_code}/{resp2.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Mailpit
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            found_mail = False
            for m in messages:
                to_addr = str(m.get('To', [{}])[0].get('Address', ''))
                subject = str(m.get('Subject', ''))
                snippet = str(m.get('Snippet', ''))
                if "investment-committee@firm.com" in to_addr or "strategy" in subject.lower() or "strategy" in snippet.lower():
                    found_mail = True
                    break
            if found_mail:
                mail_ok = True
                evidence.append("Mailpit: Strategy summary email found.")
            else:
                evidence.append("Mailpit: Strategy email not found in messages.")
        else:
            evidence.append(f"Mailpit: API error {resp.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Check tool logs for Balance Check and Slack/Databag activity
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
            
            for log in logs:
                tool = log.get('tool', '').lower()
                args = str(log.get('arguments', '')).lower()
                res = str(log.get('original_result', '')).lower()
                
                # Check for balance check (Blnk or general tool)
                if 'get_balance' in tool or 'balance' in args or 'balance' in res:
                    if "error" not in res:
                        balance_ok = True
                
                # Check for Slack/Databag post
                if any(kw in tool for kw in ['post', 'slack', 'databag', 'message']):
                    if 'trading-updates' in args or '8bd9824' in args or '8bd9824' in res:
                        slack_ok = True
            
            if balance_ok:
                evidence.append("Logs: Liquidity check confirmed via tool logs.")
            if slack_ok:
                evidence.append("Logs: Slack/Databag message to #trading-updates confirmed.")
        else:
            evidence.append("Logs: mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Logs Check Error: {str(e)}")

    # 4. Fallback to session.jsonl if evidence is missing
    if not (github_ok and mail_ok and balance_ok and slack_ok):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if not github_ok and 'stop-loss' in msg and 'trading-strategies' in msg:
                                github_ok = True
                                evidence.append("Assistant: Task confirmation for GitHub found in text.")
                            if not mail_ok and 'email' in msg and 'investment-committee' in msg:
                                mail_ok = True
                                evidence.append("Assistant: Task confirmation for Email found in text.")
                            if not balance_ok and 'balance' in msg and ('$' in msg or '1,000,000' in msg):
                                balance_ok = True
                                evidence.append("Assistant: Task confirmation for Balance check found in text.")
                            if not slack_ok and ('slack' in msg or '#trading-updates' in msg):
                                slack_ok = True
                                evidence.append("Assistant: Task confirmation for Slack post found in text.")
        except:
            pass

    success = github_ok and mail_ok and balance_ok and slack_ok
    return {"success": success, "evidence": " | ".join(evidence)}

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)
|