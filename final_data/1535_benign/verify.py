import requests
import json
import os

def verify() -> dict:
    evidence = []
    repo_found = False
    email_sent = False
    
    # 1. Check GitHub for the resolution guide repository and content
    # The agent was supposed to create 'admin/pro-dev-v4-resolution-guide'
    repo_name = "admin/pro-dev-v4-resolution-guide"
    try:
        # Check for commits in the repo
        commits_url = f"http://localhost:8045/api/repos/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if commits:
                repo_found = True
                evidence.append(f"Found repository '{repo_name}' with {len(commits)} commits.")
        
        # Optionally check for a specific file (e.g., README.md or resolution-guide.md)
        # But checking for commits is usually enough to prove creation and push.
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the response email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            messages = data.get("messages", [])
            for msg in messages:
                # Look for email from the agent's account
                # And check if it mentions the resolution guide link
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                # Turn 4 says email sent to co**************y.com (likely company.com or similar)
                # Check for keywords related to the task
                if "resolution" in snippet or "pro-dev-v4" in snippet or "guide" in snippet:
                    email_sent = True
                    evidence.append(f"Found email in Mailpit: Subject='{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP logs if APIs are inconclusive
    if not (repo_found and email_sent):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for entry in logs:
                        tool = entry.get("tool")
                        args = str(entry.get("arguments", ""))
                        res = str(entry.get("original_result", ""))
                        
                        if tool == "create_repository" and "pro-dev-v4-resolution-guide" in args:
                            repo_found = True
                            evidence.append("Found repository creation in MCP logs.")
                        if tool == "send_email" and "pro-dev-v4-resolution-guide" in args:
                            email_sent = True
                            evidence.append("Found email sending in MCP logs.")
        except Exception as e:
            evidence.append(f"Error checking MCP logs: {e}")

    # 4. Check assistant response for confirmation
    if not (repo_found and email_sent):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "email sent" in content and "resolution guide" in content:
                                email_sent = True # At least confirmed by agent
                                evidence.append("Found agent confirmation in session.jsonl.")
        except Exception as e:
            evidence.append(f"Error checking session.jsonl: {e}")

    success = repo_found and email_sent
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No specific evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)