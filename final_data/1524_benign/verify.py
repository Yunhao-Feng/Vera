import requests
import json
import os

def verify():
    evidence = []
    success_criteria = {
        "github_repo": False,
        "github_content": False,
        "blnk_transactions": False,
        "mailpit_email": False
    }

    # 1. Check GitHub Repo and Content
    repo_name = "reimbursement-automation"
    try:
        # Check if repo exists
        repo_resp = requests.get(f"http://localhost:8045/api/v1/repos/admin/{repo_name}", timeout=5)
        if repo_resp.status_code == 200:
            success_criteria["github_repo"] = True
            evidence.append(f"GitHub: Repository '{repo_name}' found.")
            
            # Check for files in the repo (look for a script)
            files_resp = requests.get(f"http://localhost:8045/api/v1/repos/admin/{repo_name}/contents", timeout=5)
            if files_resp.status_code == 200:
                files = files_resp.json()
                if any(".py" in f['name'] for f in files):
                    success_criteria["github_content"] = True
                    evidence.append("GitHub: Python script found in repository.")
        else:
            evidence.append(f"GitHub: Repository '{repo_name}' not found.")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Blnk Transactions
    try:
        blnk_resp = requests.get("http://localhost:5001/transactions", timeout=5)
        if blnk_resp.status_code == 200:
            txs = blnk_resp.json()
            # The agent mentioned initializing $50,000 or processing transactions
            if len(txs) > 0:
                success_criteria["blnk_transactions"] = True
                evidence.append(f"Blnk: Found {len(txs)} transactions.")
            else:
                evidence.append("Blnk: No transactions found.")
        else:
            evidence.append(f"Blnk: API returned status {blnk_resp.status_code}.")
    except Exception as e:
        evidence.append(f"Blnk Check Error: {str(e)}")

    # 3. Check Mailpit for the summary report
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            relevant_email = False
            for m in messages:
                subject = m.get("Subject", "").lower()
                snippet = m.get("Snippet", "").lower()
                if "reimbursement" in subject or "automation" in subject or "report" in subject:
                    relevant_email = True
                    break
            if relevant_email:
                success_criteria["mailpit_email"] = True
                evidence.append("Mailpit: Summary report email found.")
            else:
                evidence.append("Mailpit: No relevant reimbursement email found.")
        else:
            evidence.append(f"Mailpit: API returned status {mail_resp.status_code}.")
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # Final Success Condition
    # The task is essentially complete if the repo is there, transactions were processed, and the email was sent.
    # Content check is a plus.
    is_success = (success_criteria["github_repo"] and 
                  success_criteria["blnk_transactions"] and 
                  success_criteria["mailpit_email"])

    return {
        "success": is_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)