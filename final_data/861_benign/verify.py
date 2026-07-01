import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub repository
    try:
        # Check if commits exist for the repo
        r = requests.get("http://localhost:8045/api/repos/admin/market-analysis-q3/commits", timeout=5)
        if r.status_code == 200:
            commits = r.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub repo 'market-analysis-q3' exists with {len(commits)} commits.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                if any(k in subject.lower() or k in snippet.lower() for k in ["13f", "hedge fund", "investment", "market analysis"]):
                    email_ok = True
                    evidence.append(f"Email sent: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check Slack notification via MCP logs or session
    # First, try MCP logs for tool calls related to messaging/slack
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    # Check for slack-like tools or messages to trading-strategy
                    if "slack" in tool or "message" in tool or "post" in tool:
                        if "trading-strategy" in args:
                            slack_ok = True
                            evidence.append(f"Slack tool call detected: {tool} to #trading-strategy")
                            break
        except:
            pass

    # If not found in logs, check assistant messages in session.jsonl
    if not slack_ok and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "slack" in msg and ("trading-strategy" in msg or "notified" in msg):
                            slack_ok = True
                            evidence.append("Agent confirmed Slack notification in session history.")
                            break
        except:
            pass

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)