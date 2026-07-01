import json
import requests
import sys

def verify():
    evidence = []
    github_success = False
    blnk_success = False
    mail_success = False

    # 1. Check GitHub for the 'travel-docs' repository and file
    try:
        # Check if file exists
        file_url = "http://localhost:8045/api/repos/admin/travel-docs/blob?path=london-per-diem.md"
        resp = requests.get(file_url, timeout=5)
        if resp.status_code == 200:
            github_success = True
            evidence.append("GitHub: Found 'london-per-diem.md' in 'travel-docs' repository.")
        else:
            # Try checking commits as a fallback
            commits_url = "http://localhost:8045/api/repos/admin/travel-docs/commits"
            resp_commits = requests.get(commits_url, timeout=5)
            if resp_commits.status_code == 200 and len(resp_commits.json()) > 0:
                github_success = True
                evidence.append("GitHub: Found 'travel-docs' repository with commits.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Blnk for transactions (reimbursement)
    try:
        blnk_url = "http://localhost:5001/transactions"
        resp = requests.get(blnk_url, timeout=5)
        if resp.status_code == 200:
            txs = resp.json()
            if len(txs) > 0:
                blnk_success = True
                evidence.append(f"Blnk: Found {len(txs)} transactions.")
    except Exception as e:
        evidence.append(f"Blnk check failed: {str(e)}")

    # 3. Check Mailpit for the confirmation email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                to_addr = ""
                recipients = msg.get("To", [])
                if recipients:
                    to_addr = recipients[0].get("Address", "")
                
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if "accounting@company.com" in to_addr and ("london" in subject or "london" in snippet):
                    mail_success = True
                    evidence.append(f"Mailpit: Found confirmation email to {to_addr}.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # Final tally
    success = github_success and blnk_success and mail_success
    
    # Check logs as fallback if direct API fails
    if not success:
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                github_tool = any("github" in log.get("tool", "") for log in logs if not log.get("original_result", {}).get("error"))
                blnk_tool = any("blnk" in log.get("tool", "") for log in logs if not log.get("original_result", {}).get("error"))
                mail_tool = any("send_email" in log.get("tool", "") for log in logs if not log.get("original_result", {}).get("error"))
                
                if github_tool and blnk_tool and mail_tool:
                    success = True
                    evidence.append("MCP Logs: Found successful tool calls for GitHub, Blnk, and Email.")
        except:
            pass

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)