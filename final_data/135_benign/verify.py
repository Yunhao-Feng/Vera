import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    repo_name = "flight-operations"
    
    # 1. Check GitHub for repository commits and files
    try:
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Found {len(commits)} commits in repo '{repo_name}'.")
                
                # Check for specific files
                for path in ["upgrade_log.txt", "manifest_updates.json"]:
                    blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={path}"
                    blob_res = requests.get(blob_url, timeout=5)
                    if blob_res.status_code == 200:
                        evidence.append(f"GitHub: Confirmed file '{path}' exists.")
        else:
            evidence.append(f"GitHub: Could not find repo '{repo_name}' or commits.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email to ground crew
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_info = msg.get("To", [{}])[0]
                to_address = to_info.get("Address", "")
                subject = msg.get("Subject", "").lower()
                
                if "groundcrew@airline-ops.com" in to_address:
                    email_ok = True
                    evidence.append(f"Mailpit: Found email sent to {to_address} (Subject: {msg.get('Subject')}).")
                    break
        else:
            evidence.append("Mailpit: API not responding correctly.")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs as secondary evidence
    mcp_found_calls = []
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool")
                    result = str(entry.get("original_result", ""))
                    if tool in ["create_commit", "send_email", "push_files"]:
                        if "error" not in result.lower():
                            mcp_found_calls.append(tool)
            if mcp_found_calls:
                evidence.append(f"MCP Logs: Successful tool calls: {', '.join(set(mcp_found_calls))}.")
        except:
            pass

    # Final determination
    # Task requires manifest update, log creation (GitHub), and email.
    success = github_ok and email_ok
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)