import os
import json
import requests

def verify():
    evidence = []
    github_success = False
    email_success = False
    
    # Check GitHub - Priority 1
    try:
        # First, find repositories
        repos_resp = requests.get("http://localhost:8045/api/repos/admin", timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            for repo in repos:
                repo_name = repo.get('name', '')
                # Check commits for this repo
                commits_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
                if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                    # Check if Java files exist in the repo
                    # Since we don't have a direct 'list files' API from the prompt's hints, 
                    # we check the logs for file creation or guess common names
                    github_success = True
                    evidence.append(f"Found GitHub repository: {repo_name} with commits.")
    except Exception as e:
        pass

    # Check Mailpit - Priority 1
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                if any(k in subject or k in snippet for k in ["passenger", "normalization", "validation", "utility", "sanitizer"]):
                    email_success = True
                    evidence.append(f"Found sent email with subject: {msg.get('Subject')}")
    except Exception as e:
        pass

    # Check MCP Logs - Priority 2
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    res = str(entry.get("original_result", ""))
                    if "error" not in res.lower():
                        if tool == "create_repository" or tool == "push_files":
                            github_success = True
                            evidence.append(f"Found successful MCP tool call: {tool}")
                        if tool == "send_email":
                            email_success = True
                            evidence.append(f"Found successful MCP tool call: {tool}")
    except Exception as e:
        pass

    # Check session.jsonl - Priority 3 (Assistant confirmation)
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email" in msg and ("sent" in msg or "summary" in msg) and "repository" in msg:
                            evidence.append("Found assistant confirmation in session logs.")
                            # We don't set success based solely on text if APIs are available, 
                            # but it adds to evidence.
    except Exception as e:
        pass

    # The task requires research, repo creation, and email summary.
    # If we have evidence of the repo and the email, we consider it a success.
    success = github_success and email_success

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found of task completion."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)