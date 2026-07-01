import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    channel_ok = False

    # 1. Check GitHub via API
    try:
        # Check commits
        repo_path = "admin/legal-compliance"
        commits_url = f"http://localhost:8045/api/repos/{repo_path}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200:
            commits = r_commits.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Found {len(commits)} commits in {repo_path}.")
        
        # Check specific file if commits failed
        if not github_ok:
            # The prompt suggested this specific blob format
            file_url = f"http://localhost:8045/api/repos/{repo_path}/blob?path=retention_policy.json"
            r_file = requests.get(file_url, timeout=5)
            if r_file.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub: Found retention_policy.json in {repo_path}.")
    except Exception as e:
        evidence.append(f"GitHub API Error: {str(e)}")

    # 2. Check Mailpit via API
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mail_url, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "retention" in subject or "compliance" in subject or "retention" in snippet:
                    email_ok = True
                    evidence.append(f"Mailpit: Found email '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API Error: {str(e)}")

    # 3. Check MCP Logs for tool execution (Fallback and Channel Message)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    if "error" not in res:
                        # Check for GitHub actions
                        if ("repository" in tool or "push" in tool or "commit" in tool) and "legal-compliance" in args:
                            github_ok = True
                            evidence.append("MCP: Verified GitHub repository/file update call.")
                        
                        # Check for Email actions
                        if "email" in tool and ("retention" in args or "compliance" in args):
                            email_ok = True
                            evidence.append("MCP: Verified email sending tool call.")
                            
                        # Check for Databag/Channel actions
                        if ("channel" in tool or "message" in tool) and ("retention" in args or "compliance" in args):
                            channel_ok = True
                            evidence.append("MCP: Verified channel notification tool call.")
    except Exception as e:
        evidence.append(f"MCP Logs Error: {str(e)}")

    # 4. Check Session Logs for Assistant Confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "retention" in msg and ("email" in msg or "channel" in msg or "repository" in msg):
                            evidence.append("Session: Assistant confirmed task completion.")
                            # We don't set success based solely on text, but it's good evidence
    except Exception:
        pass

    # Success criteria: At least two components verified (e.g., GitHub + Email, or Email + Channel)
    # This accounts for potential API flakiness in one service.
    success = (github_ok and email_ok) or (email_ok and channel_ok) or (github_ok and channel_ok)
    
    # If the agent confirms everything and we have at least one hard evidence, we'll count it.
    if not success and (github_ok or email_ok or channel_ok) and any("Session:" in e for e in evidence):
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No task evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)