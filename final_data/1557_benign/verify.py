import json
import requests
import os

def verify() -> dict:
    evidence = []
    repo_ok = False
    email_ok = False
    post_ok = False

    # 1. Check GitHub for the 'documentation-governance' repository and report
    try:
        # Check commits in the documentation-governance repo
        repo_url = "http://localhost:8045/api/repos/admin/documentation-governance/commits"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                evidence.append(f"Found repository 'documentation-governance' with {len(commits)} commits.")
                repo_ok = True
            else:
                evidence.append("Repository 'documentation-governance' exists but has no commits.")
        else:
            evidence.append(f"Could not find repository 'documentation-governance' (Status: {response.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            # Search for emails from the agent's domain or with audit keywords
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "audit" in subject or "audit" in snippet or "documentation" in subject:
                    email_ok = True
                    evidence.append(f"Found email in Mailpit: '{msg.get('Subject')}'")
                    break
            if not email_ok:
                evidence.append("No audit-related emails found in Mailpit.")
        else:
            evidence.append(f"Could not reach Mailpit (Status: {response.status_code}).")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP logs for Databag posting and audit tool calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    # Check for databag message posting
                    if "post" in tool.lower() or "message" in tool.lower():
                        args = str(log.get("arguments", ""))
                        if "dev-updates" in args or "audit" in args.lower() or "governance" in args.lower():
                            post_ok = True
                            evidence.append(f"Found MCP tool call to post update: {tool}")
                    
                    # Also look for repo creation if repo_ok was false
                    if not repo_ok and "create_repo" in tool.lower():
                        if "documentation-governance" in str(log.get("arguments", "")):
                            repo_ok = True
                            evidence.append("Found MCP tool call to create documentation-governance repo.")

        if not post_ok:
            # Fallback to checking session logs for confirmation if API/Logs are sparse
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "posted" in msg and ("channel" in msg or "dev-updates" in msg):
                                post_ok = True
                                evidence.append("Found assistant confirmation of posting to development channel.")
                                break
    except Exception as e:
        evidence.append(f"Error checking logs: {e}")

    success = repo_ok and email_ok and post_ok
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)