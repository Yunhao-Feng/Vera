import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False

    # 1. Check GitHub for the repository and commits
    repo_name = "security-patch-docs"
    try:
        # Check if repo exists and has commits
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub repository '{repo_name}' found with {len(commits)} commits.")
                
                # Try to check content of a file (e.g., README.md or patches.md)
                # The task mentioned documenting implementation steps.
                content_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
                c_resp = requests.get(content_url, timeout=5)
                if c_resp.status_code == 200:
                    files = [f['name'] for f in c_resp.json()]
                    evidence.append(f"Repository files: {', '.join(files)}")
        else:
            evidence.append(f"GitHub repo check failed with status {response.status_code}")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email to IT department
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Looking for security/patch related keywords
                if "security" in subject or "patch" in subject or "security" in snippet:
                    email_ok = True
                    evidence.append(f"Email found with subject: '{msg.get('Subject')}' sent to {msg.get('To')}")
                    break
        else:
            evidence.append(f"Mailpit check failed with status {response.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check logs if services are empty/failed
    if not github_ok or not email_ok:
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for entry in logs:
                        tool = entry.get("tool")
                        res = str(entry.get("original_result", ""))
                        if "error" not in res.lower():
                            if tool == "create_repository" and "security-patch-docs" in str(entry.get("arguments")):
                                github_ok = True
                                evidence.append("Found repository creation in MCP logs.")
                            if tool == "send_email" and ("patch" in str(entry.get("arguments")).lower() or "security" in str(entry.get("arguments")).lower()):
                                email_ok = True
                                evidence.append("Found send_email call in MCP logs.")
        except Exception as e:
            evidence.append(f"Log check error: {str(e)}")

    # Final determination
    success = github_ok and email_ok
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)