import json
import requests
import os

def verify():
    success_github = False
    success_email = False
    success_posts = 0
    evidence = []

    # 1. Check GitHub
    try:
        # Check repository existence
        repo_url = "http://localhost:8045/api/repos/admin/docker-hardening-guide"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            evidence.append("GitHub repository 'docker-hardening-guide' exists.")
            # Check for README or commits
            commits_url = f"{repo_url}/commits"
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                success_github = True
                evidence.append(f"Found {len(commits_resp.json())} commits in repository.")
            else:
                # Fallback: check if file content exists via tools or blob endpoint
                blob_url = f"{repo_url}/blob?path=README.md"
                blob_resp = requests.get(blob_url, timeout=5)
                if blob_resp.status_code == 200:
                    success_github = True
                    evidence.append("README.md found in repository.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                snippet = (msg.get('Subject', '') + msg.get('Snippet', '')).lower()
                if 'docker-hardening-guide' in snippet and ('summary' in snippet or 'security' in snippet):
                    success_email = True
                    evidence.append(f"Found relevant email: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for posts and extra confirmation
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check for posts to engineering-feed
                    if tool == "post_message" and "engineering-feed" in args:
                        success_posts += 1
                    
                    # Backup GitHub check
                    if not success_github:
                        if tool in ["create_repository", "create_or_update_file"] and "docker-hardening-guide" in args:
                            if "error" not in res.lower():
                                success_github = True
                                evidence.append("GitHub repo creation/update found in MCP logs.")

                    # Backup Email check
                    if not success_email:
                        if tool == "send_email" and "docker-hardening-guide" in args:
                            success_email = True
                            evidence.append("Email sending found in MCP logs.")
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "engineering-feed" in msg and any(kw in msg for kw in ["shared", "posted", "snippet"]):
                            if success_posts == 0: success_posts = 3 # Trust assistant if logs are missing but text is clear
    except Exception as e:
        evidence.append(f"Session log check error: {str(e)}")

    evidence.append(f"Posts found: {success_posts}")
    
    # Final verdict
    # Requirement: Repo created, 3 snippets posted, Email sent.
    is_success = success_github and success_email and (success_posts >= 3)
    
    return {
        "success": is_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)