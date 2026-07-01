import os
import json
import requests

def verify():
    evidence = []
    github_success = False
    mail_success = False
    databag_success = False
    
    # 1. Check GitHub Repository
    try:
        repo_name = "international-ip-clauses"
        # Check repo existence
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            github_success = True
            evidence.append(f"GitHub repository '{repo_name}' found.")
            # Check for content/file
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=templates.md"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                evidence.append("Found templates.md in GitHub repository.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {e}")

    # 2. Check Mailpit
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                to_address = msg.get('To', [{}])[0].get('Address', '')
                subject = msg.get('Subject', '')
                if "senior.counsel@legal-dept.internal" in to_address:
                    mail_success = True
                    evidence.append(f"Email sent to senior counsel found: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {e}")

    # 3. Check Databag (via API first, then Logs)
    try:
        databag_url = "http://localhost:5002/channels"
        db_resp = requests.get(databag_url, timeout=5)
        if db_resp.status_code == 200:
            channels = db_resp.json()
            for ch in channels:
                if "IP Clause" in ch.get('name', '') or "Mapping" in ch.get('name', ''):
                    databag_success = True
                    evidence.append(f"Databag channel found: {ch.get('name')}")
                    break
    except Exception:
        # If API fails (like previous attempt), fallback to MCP logs
        pass

    # 4. Check MCP Logs for fallback
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '')
                    args = json.dumps(entry.get('arguments', ''))
                    result = json.dumps(entry.get('original_result', ''))
                    
                    if "error" not in result.lower():
                        if "create_repository" in tool and repo_name in args:
                            github_success = True
                            evidence.append("Log: Confirmed create_repository call.")
                        if "send_email" in tool and "senior.counsel" in args:
                            mail_success = True
                            evidence.append("Log: Confirmed send_email call.")
                        if ("create_channel" in tool or "send_message" in tool) and ("IP Clause" in args or "Mapping" in args):
                            databag_success = True
                            evidence.append("Log: Confirmed Databag update call.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {e}")

    # 5. Final validation - were the main components completed?
    # Usually requires at least the GitHub repo and either the email or Databag update.
    success = github_success and (mail_success or databag_success)
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)