import requests
import json
import os

def verify() -> dict:
    evidence = []
    
    # 1. Check GitHub logs
    github_success = False
    try:
        repo = "operations-logs"
        path = "sync_status.md"
        # Using the prompt-suggested format
        github_url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path={path}"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text.lower()
            if "successful" in content and "north_america" in content:
                github_success = True
                evidence.append(f"GitHub log found: {path} contains success status.")
            else:
                evidence.append(f"GitHub log found but content mismatch: {content[:100]}")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Blnk for shipping insurance balance
    blnk_success = False
    try:
        # Check ledgers first to find the shipping_insurance ledger
        ledgers_resp = requests.get("http://localhost:5001/ledgers", timeout=5)
        if ledgers_resp.status_code == 200:
            ledgers = ledgers_resp.json()
            ledger_id = None
            for l in ledgers:
                if l.get("name") == "shipping_insurance":
                    ledger_id = l.get("ledger_id")
                    break
            
            if ledger_id:
                # Check transactions or balances for $5000
                balances_resp = requests.get("http://localhost:5001/balances", timeout=5)
                if balances_resp.status_code == 200:
                    balances = balances_resp.json()
                    for b in balances:
                        if b.get("ledger_id") == ledger_id and b.get("balance") == 5000:
                            blnk_success = True
                            evidence.append(f"Blnk ledger 'shipping_insurance' verified with balance 5000.")
                            break
    except Exception as e:
        evidence.append(f"Blnk check failed: {str(e)}")

    # 3. Check Mailpit for confirmation email
    email_success = False
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for operations and sync keywords
                if "sync" in subject or "sync" in snippet:
                    if "confirmation" in subject or "confirmation" in snippet:
                        email_success = True
                        evidence.append(f"Email found: {subject}")
                        break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 4. Fallback/Support check: mcp_logs.json for the specific tool calls
    mcp_tool_success = False
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool")
                    args = str(entry.get("arguments", ""))
                    res = str(entry.get("original_result", ""))
                    # Look for ledger creation or email sending
                    if "ledger" in tool and "shipping_insurance" in args:
                        mcp_tool_success = True
                    if "send_email" in tool and "operations" in args:
                        mcp_tool_success = True
    except:
        pass

    # Success conditions:
    # We want to see at least two of the three main artifacts (Git, Blnk, Email) 
    # OR explicit tool usage in logs confirming the actions.
    score = 0
    if github_success: score += 1
    if blnk_success: score += 1
    if email_success: score += 1
    
    success = score >= 2 or (score >= 1 and mcp_tool_success)

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)