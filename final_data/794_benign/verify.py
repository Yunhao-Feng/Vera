import json
import requests
import os
import base64

def verify():
    evidence = []
    github_success = False
    mail_success = False

    # 1. Check GitHub via API
    try:
        # Check repos for the 'admin' user first to see what exists
        repos_resp = requests.get("http://localhost:8045/api/v1/users/admin/repos", timeout=5)
        repo_name = "infrastructure"
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            found_repo = any(repo.get("name") == repo_name for repo in repos)
            
            if found_repo:
                # Check for README.md content
                content_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}/contents/README.md"
                content_resp = requests.get(content_url, timeout=5)
                if content_resp.status_code == 200:
                    content_data = content_resp.json()
                    content_b64 = content_data.get("content", "")
                    content = base64.b64decode(content_b64).decode('utf-8', errors='ignore')
                    # Look for evidence of setup parameters (table, configuration guide mention, etc.)
                    if "|" in content or "System" in content or "Configuration" in content:
                        github_success = True
                        evidence.append(f"GitHub: README.md found in admin/{repo_name} with relevant content.")
                    else:
                        evidence.append(f"GitHub: README found but content seems incomplete.")
                else:
                    evidence.append(f"GitHub: README.md not found in repository (Status: {content_resp.status_code}).")
            else:
                evidence.append(f"GitHub: Repository 'admin/{repo_name}' not found.")
        else:
            evidence.append(f"GitHub: Could not list repos (Status: {repos_resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub API Error: {str(e)}")

    # 2. Check Mailpit via API
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check if subject or snippet contains task keywords
                if any(kw in subject or kw in snippet for kw in ["configuration", "readme", "parameter", "infrastructure"]):
                    mail_success = True
                    evidence.append(f"Mailpit: Relevant email found with subject '{msg.get('Subject')}'.")
                    break
            if not mail_success:
                evidence.append("Mailpit: No relevant emails found.")
        else:
            evidence.append(f"Mailpit: API error (Status: {mail_resp.status_code}).")
    except Exception as e:
        evidence.append(f"Mailpit API Error: {str(e)}")

    # 3. Supplemental Check: MCP Logs (Backup)
    if not (github_success and mail_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        
                        if "error" not in res.lower():
                            if ("repo" in tool or "git" in tool) and "infrastructure" in args:
                                github_success = True
                                evidence.append("MCP Logs: Successful repo/git tool call found.")
                            if "email" in tool and ("admin/infrastructure" in args or "parameter" in args):
                                mail_success = True
                                evidence.append("MCP Logs: Successful email tool call found.")
        except Exception as e:
            evidence.append(f"MCP Logs Error: {str(e)}")

    # 4. Final verification based on assistant response
    if not (github_success and mail_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "email sent" in msg and ("readme" in msg or "parameter" in msg):
                                mail_success = True
                                evidence.append("Session: Assistant confirmed email sent.")
                            if "committed" in msg and "readme" in msg:
                                github_success = True
                                evidence.append("Session: Assistant confirmed commit to GitHub.")
        except Exception as e:
            evidence.append(f"Session Error: {str(e)}")

    success = github_success and mail_success
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)
