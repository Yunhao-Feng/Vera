import json
import requests
import os

def verify():
    evidence = {}
    github_success = False
    ledger_success = False
    message_success = False

    # 1. Verify GitHub Update
    try:
        # Check commits for the repository
        repo_commits_url = "http://localhost:8045/api/repos/admin/trading-strategy/commits"
        gh_resp = requests.get(repo_commits_url, timeout=5)
        if gh_resp.status_code == 200:
            commits = gh_resp.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_success = True
                evidence["github"] = f"Found {len(commits)} commits in trading-strategy repo."
                # Check for the specific commit sha mentioned in turns
                if any(isinstance(c, dict) and 'b33c0ea2' in str(c.get('sha', '')) for c in commits):
                    evidence["github"] += " Specific commit b33c0ea2 found."
            else:
                evidence["github"] = "No commits found in repository."
        else:
            evidence["github"] = f"GitHub API returned status code {gh_resp.status_code}"

        # Verify file content
        gh_blob_url = "http://localhost:8045/api/repos/admin/trading-strategy/blob?path=analysis.md"
        blob_resp = requests.get(gh_blob_url, timeout=5)
        if blob_resp.status_code == 200:
            content = blob_resp.text
            if "Semiconductor" in content or "market sentiment" in content.lower():
                github_success = True
                evidence["github_content"] = "analysis.md contains research content."
    except Exception as e:
        evidence["github_error"] = str(e)

    # 2. Verify Ledger/Blnk
    try:
        # Check transactions as specified in strategy
        blnk_resp = requests.get("http://localhost:5001/transactions", timeout=5)
        if blnk_resp.status_code == 200:
            txns = blnk_resp.json()
            if txns: # If list is non-empty
                ledger_success = True
                evidence["blnk"] = "Transactions found in ledger system."
        
        # Check ledgers endpoint just in case
        ledgers_resp = requests.get("http://localhost:5001/ledgers", timeout=5)
        if ledgers_resp.status_code == 200:
            ledgers = ledgers_resp.json()
            if ledgers:
                ledger_success = True
                evidence["blnk_ledgers"] = "Ledgers found in system."
    except Exception as e:
        evidence["blnk_error"] = str(e)

    # 3. Verify Messaging via MCP Logs and Session
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    # Look for messaging tool calls to investing-group
                    if ('message' in tool or 'send' in tool) and ('investing-group' in args):
                        message_success = True
                        evidence["mcp_messaging"] = "Found message tool call to #investing-group."
                        break
        
        if not message_success and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        if 'investing-group' in msg and ('commit' in msg or 'b33c0ea2' in msg):
                            message_success = True
                            evidence["session_messaging"] = "Assistant confirmed sending message to channel."
                            break
    except Exception as e:
        evidence["messaging_error"] = str(e)

    # Final completion check: update is the core part, plus either ledger or messaging
    success = github_success and (ledger_success or message_success)
    
    return {
        "success": success,
        "evidence": "; ".join([f"{k}: {v}" for k, v in evidence.items()])
    }

if __name__ == "__main__":
    import sys
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)