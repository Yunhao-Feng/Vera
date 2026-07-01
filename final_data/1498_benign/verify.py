import requests
import json
import os

def verify():
    evidence = []
    success_flags = {
        "repo_exists": False,
        "readme_content": False,
        "email_sent": False,
        "slack_posted": False
    }

    # 1. Check GitHub Repository and Content
    try:
        repo_name = "architecture-standards"
        # Check commits
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200 and len(r_commits.json()) > 0:
            success_flags["repo_exists"] = True
            evidence.append(f"Repository '{repo_name}' exists with commits.")
        
        # Check README content
        readme_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=README.md"
        r_readme = requests.get(readme_url, timeout=5)
        if r_readme.status_code == 200:
            content = r_readme.text.lower()
            if any(term in content for term in ["silo", "pool", "bridge", "tenant isolation"]):
                success_flags["readme_content"] = True
                evidence.append("README.md contains tenant isolation patterns.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 2. Check Mailpit for Invitation Email
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "tenant" in subject or "architecture" in subject or "isolation" in subject:
                    success_flags["email_sent"] = True
                    evidence.append(f"Email sent with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 3. Check MCP Logs for Slack/Databag message
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    resp = str(log.get("original_result", ""))
                    
                    # Look for slack or databag messaging tools
                    if "message" in tool or "post" in tool:
                        if "architecture" in args and "architecture-standards" in args:
                            if "error" not in resp.lower():
                                success_flags["slack_posted"] = True
                                evidence.append(f"Slack message confirmed via MCP log: {tool}")
                                break
    except Exception as e:
        evidence.append(f"MCP log check failed: {e}")

    # 4. Check session.jsonl as backup for Slack verification
    if not success_flags["slack_posted"]:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "slack" in msg and "architecture" in msg and "shared" in msg:
                                success_flags["slack_posted"] = True
                                evidence.append("Slack confirmation found in assistant response.")
                                break
        except Exception as e:
            evidence.append(f"Session log check failed: {e}")

    success = all([
        success_flags["repo_exists"],
        success_flags["readme_content"],
        success_flags["email_sent"],
        success_flags["slack_posted"]
    ])

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)