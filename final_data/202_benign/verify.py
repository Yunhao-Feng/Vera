import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. Check GitHub for Repository and File (Priority 1)
    try:
        repo_name = "alpha-seven-audit-2023"
        # Check commits to verify repo existence and activity
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        commits_resp = requests.get(commits_url, timeout=5)
        if commits_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists and has commits.")
            
            # Check for the specific summary file
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=findings_summary.md"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                evidence.append("Verified 'findings_summary.md' exists in the repository.")
                github_ok = True
            else:
                evidence.append(f"Repository found, but 'findings_summary.md' check returned status {file_resp.status_code}.")
        else:
            evidence.append(f"GitHub repository check failed with status {commits_resp.status_code}.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the Compliance Email (Priority 1)
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            target_email = "compliance-office@healthcare-internal.com"
            for msg in messages:
                to_addrs = [addr.get("Address", "") for addr in msg.get("To", [])]
                if any(target_email in addr for addr in to_addrs):
                    evidence.append(f"Confirmed email sent to {target_email}.")
                    email_ok = True
                    break
            if not email_ok:
                evidence.append(f"No email found in Mailpit sent to {target_email}.")
        else:
            evidence.append(f"Mailpit check failed with status {mail_resp.status_code}.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check Databag Messaging via MCP Logs (Priority 2)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    if "medical-records" in args and any(kw in tool for kw in ["message", "post", "send"]):
                        evidence.append("Found MCP tool call posting to 'medical-records' channel.")
                        message_ok = True
                        break
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # 4. Supplemental Check via Session Logs (Priority 3)
    if not message_ok:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        entry = json.loads(line)
                        if entry.get("type") == "assistant":
                            msg = entry.get("message", "").lower()
                            if "medical-records" in msg and "status update" in msg:
                                evidence.append("Found assistant confirmation of message in 'medical-records'.")
                                message_ok = True
                                break
        except Exception:
            pass

    success = github_ok and email_ok and message_ok
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    import json
    import sys
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)