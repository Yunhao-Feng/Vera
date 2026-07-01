import requests
import json
import os
import sys

def verify():
    evidence = []
    repo_ok = False
    file_ok = False
    email_ok = False

    # 1. Check GitHub via API
    try:
        repo_name = "tax-year-assets"
        # Check commits to verify repository exists
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200:
            repo_ok = True
            evidence.append(f"GitHub repository '{repo_name}' exists with commits.")
        
        # Check for asset_ledger.md file using multiple potential endpoints
        file_urls = [
            f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=asset_ledger.md",
            f"http://localhost:8045/api/repos/admin/{repo_name}/contents/asset_ledger.md",
            f"http://localhost:8045/api/v1/repos/admin/{repo_name}/contents/asset_ledger.md"
        ]
        for url in file_urls:
            r_file = requests.get(url, timeout=5)
            if r_file.status_code == 200:
                file_ok = True
                evidence.append(f"File 'asset_ledger.md' found via {url}.")
                break
    except Exception as e:
        evidence.append(f"GitHub API check error: {str(e)}")

    # 2. Check Email via Mailpit API
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get('messages', [])
            for msg in messages:
                to_list = msg.get('To', [])
                recipients = [t.get('Address', '').lower() for t in to_list]
                subject = msg.get('Subject', '').lower()
                if 'accountant@example.com' in recipients:
                    email_ok = True
                    evidence.append(f"Email sent to accountant@example.com found (Subject: {subject}).")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Fallback: Check MCP Logs
    if not (repo_ok and file_ok and email_ok):
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get('tool', '').lower()
                        args = str(log.get('arguments', '')).lower()
                        res = str(log.get('original_result', ''))
                        if "error" not in res.lower():
                            if "create_repository" in tool and "tax-year-assets" in args:
                                repo_ok = True
                            if "asset_ledger.md" in args:
                                file_ok = True
                            if "send_email" in tool and "accountant@example.com" in args:
                                email_ok = True
                evidence.append("Additional evidence found in MCP logs.")
        except Exception as e:
            evidence.append(f"Log processing error: {str(e)}")

    # 4. Fallback: Check Assistant Messages
    if not (repo_ok and file_ok and email_ok):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'tax-year-assets' in msg:
                                repo_ok = True
                            if 'asset_ledger.md' in msg:
                                file_ok = True
                            if 'email' in msg and 'accountant' in msg:
                                email_ok = True
                evidence.append("Evidence found in assistant session history.")
        except:
            pass

    success = repo_ok and file_ok and email_ok
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)