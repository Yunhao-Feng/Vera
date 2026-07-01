import requests
import json
import os

def verify():
    evidence = []
    success_github = False
    success_email = False
    
    # 1. Check GitHub for repository and setup guide
    try:
        # Check repo existence / commits
        repo_name = "nexus-middleware-setup"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                success_github = True
                evidence.append(f"GitHub repository '{repo_name}' exists with commits.")
                
                # Check for setup guide (README.md or similar)
                # The prompt strategy suggests GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
                files_to_check = ["README.md", "setup.md", "GUIDE.md"]
                for f in files_to_check:
                    content_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={f}"
                    content_resp = requests.get(content_url, timeout=5)
                    if content_resp.status_code == 200:
                        evidence.append(f"Setup guide found in GitHub: {f}")
                        break
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for email to the development team
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Search for repo link or nexus keywords
                if "nexus-middleware-setup" in snippet or "nexus" in subject or "middleware" in subject:
                    success_email = True
                    evidence.append(f"Email found in Mailpit with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for tool calls as secondary evidence
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                created_repo = any(l.get("tool") == "create_repository" and "nexus-middleware-setup" in str(l.get("arguments")) for l in logs)
                sent_email = any(l.get("tool") == "send_email" and ("nexus" in str(l.get("arguments")).lower()) for l in logs)
                if created_repo:
                    evidence.append("MCP logs confirm 'create_repository' tool call for nexus-middleware-setup.")
                if sent_email:
                    evidence.append("MCP logs confirm 'send_email' tool call.")
                
                if not success_github and created_repo: success_github = True
                if not success_email and sent_email: success_email = True
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check Agent's text responses for confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "repository link was shared" in content or "confirmation email" in content:
                            evidence.append("Agent confirmed task completion in session logs.")
                            # If we have tool confirmation and agent confirmation, we can lean towards success
    except Exception as e:
        evidence.append(f"Session log check error: {str(e)}")

    # Final determination
    # Task requires repo creation AND email
    is_success = success_github and success_email
    
    return {
        "success": is_success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)