import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub for the recruitment repo and proposal
    try:
        # Check commits in the recruitment repo
        github_url = "http://localhost:8045/api/repos/admin/recruitment/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Found {len(commits)} commits in admin/recruitment.")
            else:
                evidence.append("GitHub: Repository exists but no commits found.")
        else:
            evidence.append(f"GitHub: Repository check returned status {response.status_code}.")
    except Exception as e:
        evidence.append(f"GitHub: Error checking repository: {str(e)}")

    # 2. Check Mailpit for the email to finance
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = (msg.get("Snippet", "") + msg.get("Subject", "")).lower()
                if "finance" in snippet or "budget" in snippet or "cloud architect" in snippet:
                    email_ok = True
                    evidence.append(f"Mailpit: Found relevant email with subject '{msg.get('Subject')}'")
                    break
            if not email_ok:
                evidence.append("Mailpit: No relevant emails found for finance/budget.")
        else:
            evidence.append(f"Mailpit: API returned status {response.status_code}.")
    except Exception as e:
        evidence.append(f"Mailpit: Error checking emails: {str(e)}")

    # 3. Check MCP logs for Slack message or Databag post
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    # Check for messaging tools or content
                    if any(kw in tool for kw in ["slack", "message", "databag", "post", "channel"]):
                        if "meeting" in args or "budget" in args or "finalize" in args:
                            slack_ok = True
                            evidence.append(f"MCP Logs: Found successful messaging tool call ({tool}).")
                            break
            if not slack_ok:
                evidence.append("MCP Logs: No Slack/Messaging tool calls found in logs.")
        else:
            evidence.append("MCP Logs: mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"MCP Logs: Error reading logs: {str(e)}")

    # 4. Fallback/Corroboration: Check session.jsonl
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and "slack" in msg:
                            assistant_confirmed = True
            if assistant_confirmed:
                evidence.append("Session: Assistant confirmed completion in chat.")
    except Exception as e:
        evidence.append(f"Session: Error reading session: {str(e)}")

    # Final logic
    # We prioritize GitHub + Email + Slack evidence. 
    # If the tool logs or direct API checks confirm all three, it's a success.
    # If one is missing but the assistant clearly stated it and we have evidence for the others, we check.
    success = (github_ok and email_ok and (slack_ok or assistant_confirmed))

    return {
        "success": bool(success),
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)