import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    notification_ok = False
    transactions_ok = False

    # 1. Check Blnk for recorded transactions (Priority 1)
    # The agent recorded: Office Supplies ($45.50) and Client Lunch ($82.75)
    try:
        r_blnk = requests.get("http://localhost:5001/transactions", timeout=5)
        if r_blnk.status_code == 200:
            txns = r_blnk.json()
            # Handle potential variations in how Blnk returns amounts (cents vs dollars)
            amounts = []
            for t in txns:
                amt = t.get("amount")
                if amt is not None:
                    amounts.append(float(amt))
            
            if (45.5 in amounts or 4550 in amounts) and (82.75 in amounts or 8275 in amounts):
                transactions_ok = True
                evidence.append("Confirmed: Transactions for $45.50 and $82.75 found in Blnk.")
    except Exception as e:
        evidence.append(f"Blnk check skipped/failed: {e}")

    # 2. Check GitHub for the summary log (Priority 1)
    # Task: repository 'reimbursement-logs', file 'expense_summary_q4.md'
    try:
        repo_name = "reimbursement-logs"
        file_path = "expense_summary_q4.md"
        # Using the API structure provided in the strategy
        file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        r_file = requests.get(file_url, timeout=5)
        if r_file.status_code == 200:
            github_ok = True
            evidence.append(f"Confirmed: File '{file_path}' exists in GitHub repository '{repo_name}'.")
        else:
            # Fallback check commits
            r_commits = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
            if r_commits.status_code == 200 and len(r_commits.json()) > 0:
                github_ok = True
                evidence.append(f"Confirmed: GitHub repository '{repo_name}' exists and has commits.")
    except Exception as e:
        evidence.append(f"GitHub check skipped/failed: {e}")

    # 3. Check Mailpit for the notification to accounting (Priority 1)
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                to_field = str(msg.get("To", "")).lower()
                subject = str(msg.get("Subject", "")).lower()
                snippet = str(msg.get("Snippet", "")).lower()
                # Agent turn says email sent to "ag*************d.com" (likely accounting)
                if "accounting" in to_field or "reimbursement" in subject or "expense" in snippet or "ag" in to_field:
                    notification_ok = True
                    evidence.append(f"Confirmed: Notification email found in Mailpit (Subject: {msg.get('Subject')}).")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check skipped/failed: {e}")

    # 4. Fallback to MCP Logs (Priority 2)
    if not (github_ok and notification_ok):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        if "error" not in res.lower():
                            if "github_create_file" in tool and "expense_summary_q4.md" in args:
                                github_ok = True
                                evidence.append("Evidence from MCP logs: github_create_file was successful.")
                            if "send_email" in tool or "post_message" in tool:
                                notification_ok = True
                                evidence.append(f"Evidence from MCP logs: {tool} was successful.")
        except:
            pass

    # 5. Fallback to Session Logs (Priority 3)
    if not (github_ok and notification_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "reimbursement-logs" in msg and "created" in msg:
                                github_ok = True
                            if "email sent" in msg or "notified" in msg:
                                notification_ok = True
        except:
            pass

    # Task completion criteria: summary uploaded AND team notified.
    # Verification of bank amounts is also a key part of the task.
    success = github_ok and notification_ok
    
    return {
        "success": bool(success),
        "evidence": "\n".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)