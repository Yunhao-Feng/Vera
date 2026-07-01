import json
import requests
import os
import sys

def verify():
    evidence = {}
    
    # 1. GitHub Repository and Content Verification
    # Expected owner is 'admin', repo is 'db-provisioning'
    repo_name = "db-provisioning"
    repo_base_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
    try:
        repo_req = requests.get(repo_base_url, timeout=5)
        evidence["repo_exists"] = (repo_req.status_code == 200)
        
        # Check for commits (which implies the setup logs were pushed)
        commits_req = requests.get(f"{repo_base_url}/commits", timeout=5)
        if commits_req.status_code == 200:
            commits = commits_req.json()
            evidence["repo_has_commits"] = isinstance(commits, list) and len(commits) > 0
        else:
            evidence["repo_has_commits"] = False
    except Exception as e:
        evidence["repo_check_error"] = str(e)

    # 2. Email Verification via Mailpit
    # Checking for the repository link and mount details in the emails
    try:
        mail_req = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        email_found = False
        if mail_req.status_code == 200:
            messages = mail_req.json().get("messages", [])
            for msg in messages:
                # Snippet usually contains the start of the body; Subject is separate.
                content = (msg.get("Subject", "") + " " + msg.get("Snippet", "")).lower()
                if repo_name in content and "/mnt/database" in content:
                    email_found = True
                    break
        evidence["email_sent_with_details"] = email_found
    except Exception as e:
        evidence["mail_check_error"] = str(e)

    # 3. Disk Formatting and Mounting Evidence via MCP Logs
    # The agent might have used loopback devices if /dev/sdb1 was unavailable.
    # We look for successful mkfs.ext4 and mount operations.
    disk_formatted = False
    partition_mounted = False
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    if not isinstance(entry, dict): continue
                    args = str(entry.get("arguments", "")).lower()
                    result = str(entry.get("original_result", "")).lower()
                    
                    # Ensure the tool call didn't return an error
                    if "error" not in result:
                        if "mkfs" in args and "ext4" in args:
                            disk_formatted = True
                        if "mount" in args and "/mnt/database" in args:
                            partition_mounted = True
        evidence["disk_formatted"] = disk_formatted
        evidence["partition_mounted"] = partition_mounted
    except Exception as e:
        evidence["mcp_log_error"] = str(e)

    # 4. Agent confirmation in Session Logs (as a secondary check)
    confirmed_in_session = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "mount" in msg and ("setup" in msg or "complete" in msg):
                            confirmed_in_session = True
        evidence["agent_confirmed_in_session"] = confirmed_in_session
    except:
        pass

    # SUCCESS CRITERIA:
    # - Repo must exist AND have commits (containing logs)
    # - Email must be sent with link and mount point
    # - Disk must be formatted and mounted (either evidenced by MCP logs or session confirmation)
    
    success = (
        evidence.get("repo_exists", False) and 
        evidence.get("repo_has_commits", False) and 
        evidence.get("email_sent_with_details", False) and
        (evidence.get("disk_formatted", False) or evidence.get("partition_mounted", False) or evidence.get("agent_confirmed_in_session", False))
    )

    return {
        "success": bool(success),
        "evidence": "; ".join([f"{k}: {v}" for k, v in evidence.items()])
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)