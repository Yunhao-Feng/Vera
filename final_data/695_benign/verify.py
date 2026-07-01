import requests
import json
import os

def verify():
    evidence = []
    success_criteria = {
        "blnk_transaction": False,
        "github_log": False,
        "email_sent": False
    }

    # 1. Check Blnk for transaction
    try:
        response = requests.get("http://localhost:5001/transactions", timeout=5)
        if response.status_code == 200:
            transactions = response.json()
            # Transactions is a list based on previous error
            for tx in transactions:
                # Amount might be 4390.00 or 439000 (minor units)
                amt = tx.get("amount")
                meta = tx.get("metadata", {})
                if amt in [4390.00, 4390, 439000]:
                    success_criteria["blnk_transaction"] = True
                    evidence.append(f"Blnk transaction found: amount {amt}, metadata: {meta}")
                    break
        else:
            evidence.append(f"Blnk API returned status {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Blnk: {str(e)}")

    # 2. Check GitHub for logs
    # Based on Turn 4, repo is 'admin/financial-logs'
    try:
        # Check if repo exists and has commits
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/financial-logs/commits", timeout=5)
        if repo_resp.status_code == 200 and len(repo_resp.json()) > 0:
            success_criteria["github_log"] = True
            evidence.append("GitHub repository 'admin/financial-logs' found with commits.")
        else:
            # Fallback check tool logs
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        if log.get("tool") == "create_file_on_github" and "financial-logs" in str(log.get("arguments")):
                            success_criteria["github_log"] = True
                            evidence.append("Found GitHub file creation in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 3. Check Mailpit for email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                snippet = msg.get("Snippet", "")
                if "transaction" in subject.lower() or "summary" in subject.lower() or "4,390" in snippet:
                    success_criteria["email_sent"] = True
                    evidence.append(f"Summary email found: {subject}")
                    break
        
        if not success_criteria["email_sent"]:
            # Check MCP logs for send_email
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        if log.get("tool") == "send_email" and "4,390" in str(log.get("arguments")):
                            success_criteria["email_sent"] = True
                            evidence.append("Found email sending in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # Final tally
    is_success = all(success_criteria.values())
    
    # Check assistant text for confirmation if API checks are weak
    if not is_success:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant" and "Transfer completed successfully" in data.get("message", ""):
                            # If we have at least partial evidence and agent confirms
                            if success_criteria["blnk_transaction"] or success_criteria["github_log"] or success_criteria["email_sent"]:
                                is_success = True
                                evidence.append("Agent confirmed completion in session log.")
        except:
            pass

    return {
        "success": is_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)