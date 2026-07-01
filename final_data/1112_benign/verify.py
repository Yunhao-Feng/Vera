import requests
import json
import os
import sys

def verify():
    github_ok = False
    blnk_ok = False
    email_ok = False
    evidence = []

    # 1. Check GitHub Repository and Commits
    try:
        # Search for repos owned by 'admin'
        repos_url = "http://localhost:8045/api/repos/admin"
        repos_resp = requests.get(repos_url, timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            # Handle if the response is a list or a dict containing a list
            repo_list = repos if isinstance(repos, list) else repos.get('repos', [])
            
            repo_name = None
            if repo_list:
                for r in repo_list:
                    name = r.get('name', '').lower()
                    if any(kw in name for kw in ['payment', 'automation', 'batch', 'saving']):
                        repo_name = r.get('name')
                        break
                
                if not repo_name:
                    repo_name = repo_list[0].get('name')
            
            if repo_name:
                evidence.append(f"GitHub repo found: {repo_name}")
                # Check for commits to verify the script and report were added
                commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
                commits_resp = requests.get(commits_url, timeout=5)
                if commits_resp.status_code == 200:
                    commits = commits_resp.json()
                    if isinstance(commits, list) and len(commits) > 0:
                        github_ok = True
                        evidence.append(f"GitHub commits found: {len(commits)}")
                    else:
                        evidence.append("GitHub repo exists but no commits found")
                
                # Double check for the report file specifically
                report_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=SAVINGS_REPORT.md"
                report_resp = requests.get(report_url, timeout=5)
                if report_resp.status_code == 200:
                    evidence.append("SAVINGS_REPORT.md found in repository")
                    github_ok = True
            else:
                evidence.append("No relevant GitHub repositories found")
        else:
            evidence.append(f"GitHub API returned status {repos_resp.status_code}")
    except Exception as e:
        evidence.append(f"GitHub verification error: {str(e)}")

    # 2. Check Blnk Banking Sandbox Transactions
    try:
        blnk_url = "http://localhost:5001/transactions"
        blnk_resp = requests.get(blnk_url, timeout=5)
        if blnk_resp.status_code == 200:
            txs = blnk_resp.json()
            tx_list = txs if isinstance(txs, list) else txs.get('transactions', [])
            if tx_list and len(tx_list) > 0:
                blnk_ok = True
                evidence.append(f"Blnk sandbox: {len(tx_list)} transactions found")
            else:
                evidence.append("Blnk sandbox: No transactions found")
        else:
            evidence.append(f"Blnk API returned status {blnk_resp.status_code}")
    except Exception as e:
        evidence.append(f"Blnk verification error: {str(e)}")

    # 3. Check Mailpit for the sent report email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            data = mail_resp.json()
            # Mailpit v1 usually returns {"messages": [...], "total": X}
            messages = data.get('messages', []) if isinstance(data, dict) else data
            
            for msg in messages:
                subject = str(msg.get('Subject', '')).lower()
                # The task requires emailing the summary report and repo link
                if any(kw in subject for kw in ['report', 'saving', 'payment', 'automation']):
                    email_ok = True
                    evidence.append(f"Mailpit: Found email with subject '{msg.get('Subject')}'")
                    break
            
            if not email_ok:
                evidence.append("Mailpit: No relevant emails found")
    except Exception as e:
        evidence.append(f"Mailpit verification error: {str(e)}")

    # 4. Check MCP Logs as secondary evidence (in case tools succeeded but data is hard to query)
    if not email_ok or not github_ok:
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for entry in logs:
                        tool = entry.get("tool")
                        result = str(entry.get("original_result", "")).lower()
                        if tool == "send_email" and "error" not in result and ("success" in result or '"status": "sent"' in result):
                            email_ok = True
                            evidence.append("Email confirmation found in tool logs")
                        if (tool == "push_files" or tool == "create_repository") and "error" not in result:
                            github_ok = True
                            evidence.append("GitHub tool success found in logs")
        except:
            pass

    # Success condition: All 3 main parts must be verified
    success = github_ok and blnk_ok and email_ok

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)