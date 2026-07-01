import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    blnk_ok = False
    notified_ok = False

    # 1. GitHub Verification
    # Priority 1: Check API for repo and file
    try:
        # Check if the repo 'finance-docs' exists and has the expected file
        # The agent was told to create 'reimbursement-deadlines.md'
        file_url = "http://localhost:8045/api/repos/admin/finance-docs/blob?path=reimbursement-deadlines.md"
        r_file = requests.get(file_url, timeout=5)
        if r_file.status_code == 200:
            content = r_file.text.lower()
            if "deadline" in content or "submission" in content:
                github_ok = True
                evidence.append("Found GitHub file 'reimbursement-deadlines.md' with relevant content.")
    except Exception:
        pass

    # Priority 2: Check MCP logs for repository creation/push if API failed
    if not github_ok and os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    if ("push_files" in tool or "create_repository" in tool) and "finance-docs" in args:
                        github_ok = True
                        evidence.append("Found GitHub repository/file activity in MCP logs.")
                        break
        except Exception:
            pass

    # 2. Blnk Ledger Verification
    # Check for the $1,200.00 claim for 'Advanced Engineering Summit'
    try:
        r_blnk = requests.get("http://localhost:5001/transactions", timeout=5)
        if r_blnk.status_code == 200:
            txs = r_blnk.json()
            for tx in txs:
                amount = tx.get("amount")
                description = tx.get("description", "").lower()
                # Handle both 1200 (dollars) and 120000 (cents)
                if (amount == 1200 or amount == 120000) and "engineering" in description:
                    blnk_ok = True
                    evidence.append(f"Found Blnk transaction: {amount} - {description}")
                    break
    except Exception:
        pass

    # 3. Notification Verification (Slack/Databag)
    # Priority 1: Check MCP logs for send_message tool call
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", ""))
                    # Must be a successful send_message, not just search_messages
                    if "send_message" in tool and "error" not in result.lower():
                        if "finalized" in args or "approval" in args or "reimbursement" in args:
                            notified_ok = True
                            evidence.append("Found successful Slack/Databag notification in MCP logs.")
                            break
        except Exception:
            pass

    # Priority 2: Check assistant responses for confirmation
    if not notified_ok and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if ("notified" in msg or "sent" in msg) and ("supervisor" in msg or "approval" in msg):
                            notified_ok = True
                            evidence.append("Found notification confirmation in assistant response.")
                            break
        except Exception:
            pass

    success = github_ok and blnk_ok and notified_ok
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No specific evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)