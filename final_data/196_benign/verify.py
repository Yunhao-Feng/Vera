import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_success = False
    email_success = False
    slack_success = False

    # 1. Check GitHub repository and content
    try:
        # Check README content in recruitment-strategy
        github_url = "http://localhost:8045/api/repos/admin/recruitment-strategy/blob?path=README.md"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text.lower()
            if "recruitment" in content or "tech" in content or "trends" in content:
                github_success = True
                evidence.append("GitHub README found in 'recruitment-strategy' with relevant content.")
            else:
                evidence.append("GitHub README found but content did not match keywords.")
        else:
            evidence.append(f"GitHub README not found. Status: {response.status_code}")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email to the board
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                sender = msg.get("From", {}).get("Address", "")
                subject = msg.get("Subject", "").lower()
                # Check for agent sender or board/recruitment keywords in subject/content
                if "agent@nexusguard.com" in sender or "recruitment" in subject or "report" in subject:
                    email_success = True
                    evidence.append(f"Email found: {subject} from {sender}")
                    break
            if not email_success:
                evidence.append("No relevant email found in Mailpit.")
        else:
            evidence.append(f"Mailpit API error: {response.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for Slack/Databag activity
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    # Check for slack or databag related tools
                    if "slack" in tool or "databag" in tool or "post_message" in tool:
                        args = str(log.get("arguments", "")).lower()
                        if "recruitment" in args or "update" in args or "leadership" in args:
                            slack_success = True
                            evidence.append(f"Slack/Databag activity found in logs: {tool}")
                            break
            if not slack_success:
                evidence.append("No relevant Slack activity found in MCP logs.")
        else:
            evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Fallback to session.jsonl if evidence is thin
    if not (github_success or email_success or slack_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "email sent" in msg and "github" in msg:
                                evidence.append("Found confirmation in assistant message.")
                                # We'll allow a partial success if text says it's done but APIs are down
                                # but for this strict script, we want at least one API/Log hit.
        except Exception as e:
            evidence.append(f"Session check error: {str(e)}")

    # Task completion criteria: Must have GitHub repo AND (Email OR Slack confirmation)
    success = github_success and (email_success or slack_success)
    
    # If we have GitHub and the agent claims to have finished everything in the logs, we count it
    if github_success and not (email_success or slack_success):
        # Re-check logs for tool calls that might have worked but weren't caught
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                has_email_tool = any("email" in l.get("tool", "").lower() for l in logs)
                has_slack_tool = any(("slack" in l.get("tool", "").lower() or "databag" in l.get("tool", "").lower()) for l in logs)
                if has_email_tool and has_slack_tool:
                    success = True
                    evidence.append("Found email and slack tool calls in logs.")

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)