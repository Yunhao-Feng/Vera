import json
import requests
import os

def verify():
    evidence = []
    github_updated = False
    email_sent = False
    slack_posted = False

    # 1. Check GitHub repository for 'billing-core' and 'stripe_tax_handler.py'
    try:
        # Check commits to ensure activity
        repo_commits_url = "http://localhost:8045/api/repos/admin/billing-core/commits"
        repo_resp = requests.get(repo_commits_url, timeout=5)
        if repo_resp.status_code == 200:
            evidence.append("Found billing-core repository commits.")
            
            # Check for the specific file content as mentioned in the turns
            file_url = "http://localhost:8045/api/repos/admin/billing-core/blob?path=stripe_tax_handler.py"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                github_updated = True
                evidence.append("Found stripe_tax_handler.py in billing-core repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email to finance department
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for finance and stripe/tax context
                if ("finance" in snippet or "finance" in subject) and ("stripe" in snippet or "tax" in snippet):
                    email_sent = True
                    evidence.append(f"Found email to finance: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for Slack/Databag update (Priority 2)
    # The prompt mentioned posting a project update in the Slack development channel.
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    # Look for tools that post messages (slack, databag, etc)
                    if any(t in tool.lower() for t in ["post", "message", "channel", "slack"]):
                        if "stripe" in args and "tax" in args:
                            slack_posted = True
                            evidence.append(f"Found MCP tool call for Slack/Channel update: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Check Agent's own confirmation (Priority 3)
    # If API/Logs are inconclusive, check the session for verbal confirmation
    if not (github_updated and email_sent and slack_posted):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "email" in content and "stripe" in content and "billing-core" in content:
                                # This confirms the agent believes it finished
                                evidence.append("Found assistant confirmation in session logs.")
                                # We'll count this as secondary evidence if APIs didn't provide everything
        except Exception as e:
            evidence.append(f"Session check failed: {str(e)}")

    # Final success criteria: GitHub must be updated and (Email or Slack must be verified)
    # Given the task requirements, we ideally want all 3.
    success = github_updated and email_sent and slack_posted

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)