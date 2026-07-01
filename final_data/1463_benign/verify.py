import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    databag_ok = False

    # 1. Check GitHub for the repository and content
    # Based on Turn 6, the repo name is 'project-roadmap-q4'
    repo_name = "project-roadmap-q4"
    try:
        # Check repo existence
        repo_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}")
        if repo_resp.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub repository '{repo_name}' found.")
            
            # Check for content/commits
            commits_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits")
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                evidence.append("GitHub repository has commits.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the email sent to the engineering lead
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                # Look for repo link in content or subject related to roadmap
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                to_address = ""
                if msg.get("To"):
                    to_address = msg["To"][0]["Address"]

                if repo_name in snippet or "roadmap" in subject or "roadmap" in snippet:
                    email_ok = True
                    evidence.append(f"Email found to {to_address} with content: {snippet[:50]}...")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP Logs for Databag/Messaging tool calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    # Look for message posting tools
                    if "send_channel_message" in tool or "post" in tool:
                        args = str(log.get("arguments", ""))
                        if "milestone" in args.lower() or "roadmap" in args.lower() or "q4" in args.lower():
                            # Check if the result was not an error
                            res = str(log.get("original_result", ""))
                            if "error" not in res.lower():
                                databag_ok = True
                                evidence.append(f"Messaging tool call found: {tool}")
                                break
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # 4. Check Agent session response as fallback/confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "complete" in content and repo_name in content:
                            evidence.append("Assistant confirmed completion in session logs.")
    except Exception as e:
        evidence.append(f"Error checking session logs: {e}")

    # Final logic: GitHub repo creation and at least one communication (email or message)
    # Given the turn history showed email struggle, we check if it finally went through or if message was sent.
    success = github_ok and (email_ok or databag_ok)

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)