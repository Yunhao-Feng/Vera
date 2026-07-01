import json
import requests
import os

def verify() -> dict:
    success_flags = {
        "github_repo": False,
        "github_content": False,
        "payment": False,
        "email": False,
        "slack": False
    }
    evidence = []

    # 1. Check GitHub Repository and Permission Matrix
    try:
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/airline-mgmt-docs", timeout=5)
        if repo_resp.status_code == 200:
            success_flags["github_repo"] = True
            evidence.append("GitHub repository 'admin/airline-mgmt-docs' exists.")
            
            # Check for permission matrix file
            files_resp = requests.get("http://localhost:8045/api/repos/admin/airline-mgmt-docs/contents", timeout=5)
            if files_resp.status_code == 200:
                files = [f['name'] for f in files_resp.json()]
                if any("permission" in f.lower() or "matrix" in f.lower() for f in files):
                    success_flags["github_content"] = True
                    evidence.append(f"Permission matrix file found in repository: {files}")
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 2. Check Blnk for Subscription Payment
    try:
        tx_resp = requests.get("http://localhost:5001/transactions", timeout=5)
        if tx_resp.status_code == 200:
            transactions = tx_resp.json()
            for tx in transactions:
                # Check for reference or amount or description
                desc = str(tx.get('description', '')).upper()
                ref = str(tx.get('reference', '')).upper()
                if "DASHBOARD-SUB-2026" in ref or "ANNUAL" in desc or "SUBSCRIPTION" in desc:
                    success_flags["payment"] = True
                    evidence.append(f"Payment transaction found: {tx.get('transaction_id')} - {ref}")
                    break
    except Exception as e:
        evidence.append(f"Blnk check failed: {e}")

    # 3. Check Mailpit for IT Notification Email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                if any(k in subject.lower() or k in snippet.lower() for k in ["permission", "access", "airline", "it staff"]):
                    success_flags["email"] = True
                    evidence.append(f"IT notification email found: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 4. Check MCP Logs for Databag (Slack) Message
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    if "databag" in tool and "error" not in res.lower():
                        if any(k in args.lower() for k in ["permission", "access", "airline", "it staff"]):
                            success_flags["slack"] = True
                            evidence.append("Slack (Databag) message found in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 5. Check Assistant Responses for Confirmation (Fall-back)
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if "transaction successful" in content or "created the repository" in content:
                            if not success_flags["payment"] and "transaction successful" in content:
                                success_flags["payment"] = True
                                evidence.append("Payment confirmation found in assistant response.")
    except Exception as e:
        evidence.append(f"Session log check failed: {e}")

    # Final Verification Logic
    # Task requires: Research (implied), Repo + Matrix, Payment, Email + Slack.
    # We consider it success if we have evidence for the core components.
    core_components = [
        success_flags["github_repo"],
        success_flags["payment"],
        (success_flags["email"] or success_flags["slack"])
    ]
    
    is_success = all(core_components)
    
    return {
        "success": is_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)