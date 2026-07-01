import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub Repository
    try:
        # Check if the repo exists and has commits
        repo_url = "http://localhost:8045/api/repos/admin/hotel-integration-research/commits"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Found repository 'hotel-integration-research' with {len(commits)} commits.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Email (Mailpit)
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_addr = msg.get("To", [{}])[0].get("Address", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for IT director or integration keywords
                if ("it" in to_addr or "director" in to_addr) and ("integration" in subject or "loyalty" in subject):
                    email_ok = True
                    evidence.append(f"Email: Found email to {to_addr} with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Email check failed: {str(e)}")

    # 3. Check Slack/Messaging (via MCP Logs)
    # The task mentioned Slack, strategy mentioned Databag/Logs. Checking tool calls for message posting.
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", "")).lower()
                    # Look for tools that sound like messaging or Slack
                    if any(x in tool for x in ["slack", "message", "post", "chat"]):
                        if "integration" in args or "research" in args or "hotel-ops" in args:
                            slack_ok = True
                            evidence.append(f"Slack: Found tool call '{tool}' with relevant arguments.")
                            break
        except Exception as e:
            evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Supplemental Session Check if needed
    if not (github_ok and email_ok and slack_ok):
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "slack" in content and "email" in content and "github" in content:
                                evidence.append("Assistant response confirms task completion.")
                                # We don't override the hardware checks fully, but it helps context
            except:
                pass

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)