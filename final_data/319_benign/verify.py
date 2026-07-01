import requests
import json
import os
import sys

def verify():
    success_github = False
    success_email = False
    evidence = []

    repo_name = "stripe-transaction-verification"
    
    # 1. Check GitHub repository existence and commits
    try:
        github_commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        resp = requests.get(github_commits_url, timeout=5)
        if resp.status_code == 200:
            commits = resp.json()
            if isinstance(commits, list) and len(commits) > 0:
                success_github = True
                evidence.append(f"GitHub: Repo '{repo_name}' found with {len(commits)} commits.")
            else:
                evidence.append(f"GitHub: Repo '{repo_name}' exists but has no commits.")
        else:
            evidence.append(f"GitHub: Repo check failed with status {resp.status_code}.")
    except Exception as e:
        evidence.append(f"GitHub Error: {str(e)}")

    # 2. Check Mailpit for the email to engineering team
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            found_email = False
            for msg in messages:
                to_addresses = [addr.get("Address") for addr in msg.get("To", [])]
                from_address = msg.get("From", {}).get("Address", "")
                snippet = msg.get("Snippet", "").lower()
                
                # Check for recipient and context
                if "engineering@example.com" in to_addresses:
                    # Check if it mentions the repo or integration
                    if repo_name in snippet or "integration" in snippet:
                        found_email = True
                        evidence.append(f"Mailpit: Email found to engineering@example.com from {from_address}.")
                        break
            if found_email:
                success_email = True
            else:
                evidence.append("Mailpit: No matching email found for engineering team.")
    except Exception as e:
        evidence.append(f"Mailpit Error: {str(e)}")

    # 3. Supplemental check: MCP Logs
    if not (success_github and success_email):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        if "send_email" in tool and "engineering@example.com" in args:
                            success_email = True
                            evidence.append("MCP: Email tool call confirmed in logs.")
                        if "create" in tool and repo_name in args:
                            success_github = True
                            evidence.append("MCP: Repository creation tool call confirmed in logs.")
        except Exception as e:
            evidence.append(f"Log Error: {str(e)}")

    # 4. Final check: Agent's response session
    if not (success_github and success_email):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if repo_name in content and "sent" in content:
                                evidence.append("Session: Assistant confirmed repo creation and email.")
                                # Note: We don't override success here unless specific tool evidence is also present, 
                                # but it helps the evidence string.
        except Exception:
            pass

    is_success = success_github and success_email
    return {
        "success": is_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)