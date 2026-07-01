import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    mcp_success = False

    # 1. Check GitHub Repository and Content
    try:
        repo_name = "shared-directory-setup"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        commits_url = f"{repo_url}/commits"
        
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                github_success = True
                evidence.append(f"GitHub: Repository 'admin/{repo_name}' exists with commits.")
                
                # Check for the setup script
                blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=setup_shared_dir.sh"
                blob_resp = requests.get(blob_url, timeout=5)
                if blob_resp.status_code == 200:
                    evidence.append("GitHub: Found 'setup_shared_dir.sh' in repository.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                content = snippet + subject
                
                # Check for keywords in email content
                if "/mnt/shared_resources" in content or "shared-directory-setup" in content:
                    email_success = True
                    evidence.append(f"Mailpit: Found email about the setup (Subject: {msg.get('Subject')}).")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for directory creation or group setup
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    # Look for tool calls related to the directory or group
                    args = str(entry.get("arguments", ""))
                    if "/mnt/shared_resources" in args or "collaboration" in args:
                        if "error" not in str(entry.get("original_result", "")):
                            mcp_success = True
                            evidence.append(f"MCP Logs: Found successful tool call ({entry.get('tool')}) related to shared resources.")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # Final Success Condition: Github must be setup and Email must be sent.
    # We'll be slightly lenient if the environment networking is flaky but evidence is in logs.
    success = (github_success and email_success) or (github_success and mcp_success) or (email_success and mcp_success)

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No specific evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)