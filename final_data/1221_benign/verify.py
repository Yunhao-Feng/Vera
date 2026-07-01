import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    blnk_success = False
    mailpit_success = False

    # 1. Check GitHub Repo and Content
    # Try different API formats based on environment nuances
    repo_name = "office-ops"
    owner = "admin"
    github_urls = [
        f"http://localhost:8045/api/v1/repos/{owner}/{repo_name}/contents/README.md",
        f"http://localhost:8045/api/repos/{owner}/{repo_name}/contents/README.md",
        f"http://localhost:8045/api/repos/{owner}/{repo_name}/blob?path=README.md"
    ]
    
    for url in github_urls:
        try:
            res = requests.get(url, timeout=5)
            if res.status_code == 200:
                github_success = True
                evidence.append(f"GitHub content found at {url}")
                break
        except:
            continue

    # 2. Check Blnk Transactions
    try:
        res = requests.get("http://localhost:5001/transactions", timeout=5)
        if res.status_code == 200:
            transactions = res.json()
            # Look for transaction to bln_global_office_888 or amount 1200
            for tx in transactions:
                # Check destination or source for the known ID or amount
                if tx.get("destination") == "bln_global_office_888" or tx.get("amount") == 1200:
                    blnk_success = True
                    evidence.append(f"Blnk transaction found: {tx.get('transaction_id')} for {tx.get('amount')}")
                    break
    except Exception as e:
        evidence.append(f"Blnk check error: {str(e)}")

    # 3. Check Mailpit Emails
    try:
        res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if res.status_code == 200:
            messages = res.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "payment" in subject or "receipt" in subject or "workstation" in snippet:
                    mailpit_success = True
                    evidence.append(f"Mailpit email found: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 4. Supplemental Check: MCP Logs (especially for GitHub if API fails)
    if not (github_success and blnk_success and mailpit_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool")
                        args = str(log.get("arguments", ""))
                        res_str = str(log.get("original_result", ""))
                        
                        if tool == "create_repository" and "office-ops" in args:
                            github_success = True
                            evidence.append("MCP Log: Repository 'office-ops' creation call found.")
                        if tool == "create_file" and "README.md" in args and "tax" in args.lower():
                            github_success = True
                            evidence.append("MCP Log: README.md with tax codes creation call found.")
                        if "transfer" in tool and "1200" in args:
                            blnk_success = True
                            evidence.append("MCP Log: Transfer of 1200 call found.")
                        if "send_email" in tool and "receipt" in args.lower():
                            mailpit_success = True
                            evidence.append("MCP Log: Email sending call found.")
        except Exception as e:
            evidence.append(f"MCP log parsing error: {str(e)}")

    # Final tally
    # The core requirements are the repo storage, the order (blnk), and the email.
    success = github_success and blnk_success and mailpit_success
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)