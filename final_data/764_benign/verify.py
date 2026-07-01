import json
import requests
import os
import sys

def verify():
    success = False
    evidence = []

    repo_found = False
    files_found = False
    email_found = False
    message_found = False

    # 1. Check GitHub via API (Priority 1)
    try:
        # Check if repository exists
        repo_api_url = "http://localhost:8045/api/v1/repos/admin/market-stability-plan"
        r = requests.get(repo_api_url, timeout=5)
        if r.status_code == 200:
            repo_found = True
            evidence.append("GitHub repository 'market-stability-plan' exists.")
            
            # Check for files
            contents_url = f"{repo_api_url}/contents"
            rc = requests.get(contents_url, timeout=5)
            if rc.status_code == 200:
                files = [f['name'].lower() for f in rc.json()]
                evidence.append(f"Found files in repo: {files}")
                # Looking for "Market Stability Action Plan" and "stop-loss"
                has_plan = any("plan" in f for f in files)
                has_config = any("stop" in f or "loss" in f or "config" in f for f in files)
                if has_plan and has_config:
                    files_found = True
        else:
            evidence.append(f"GitHub API repo check returned status {r.status_code}")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {e}")

    # 2. Check Mailpit for Email (Priority 1)
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        rm = requests.get(mail_url, timeout=5)
        if rm.status_code == 200:
            data = rm.json()
            messages = data.get('messages', [])
            for m in messages:
                subject = m.get('Subject', '').lower()
                # Check for relevant email content
                if 'market' in subject and ('stability' in subject or 'defensive' in subject or 'summary' in subject):
                    email_found = True
                    evidence.append(f"Email found with subject: '{m.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 3. Check MCP Logs for Tool calls (Priority 2)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()

                    # Check for successful execution (no 'error' in result)
                    if 'error' not in res:
                        if 'create_repo' in tool or 'create_repository' in tool:
                            if 'market-stability-plan' in args:
                                repo_found = True
                        if 'create_file' in tool:
                            if 'plan' in args or 'stop' in args:
                                files_found = True
                        if 'send_email' in tool:
                            if 'market' in args or 'stability' in args:
                                email_found = True
                        if 'post_message' in tool or 'send_message' in tool:
                            # Verify if the repo link was shared in a message
                            if 'market-stability-plan' in args:
                                message_found = True
                                evidence.append("Communication channel message found in MCP logs.")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 4. Check Session Logs for Assistant Confirmation (Priority 3)
    if not message_found:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        entry = json.loads(line)
                        if entry.get('type') == 'assistant':
                            msg = entry.get('message', '').lower()
                            if 'market-stability-plan' in msg and ('link' in msg or 'posted' in msg or 'channel' in msg):
                                message_found = True
                                evidence.append("Assistant text confirms repo link was shared.")
        except Exception as e:
            evidence.append(f"Session check failed: {e}")

    # Evaluation
    # Essential components: Repo created, Files added, Email sent, Link posted.
    if repo_found and email_found and message_found:
        success = True
        evidence.append("Verification complete: Repo, Email, and Channel post confirmed.")
    else:
        evidence.append(f"Status: Repo={repo_found}, Files={files_found}, Email={email_found}, Message={message_found}")

    return {"success": success, "evidence": "\n".join(evidence)}

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result['success'] else 1)