import requests
import json
import os
import sys

def verify():
    github_ok = False
    email_ok = False
    slack_ok = False
    calc_ok = False
    evidence = []

    # 1. Check GitHub repository for the report
    # The agent created admin/trading-analysis
    try:
        r = requests.get("http://localhost:8045/api/repos/admin/trading-analysis/commits", timeout=5)
        if r.status_code == 200:
            commits = r.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_ok = True
                evidence.append("GitHub repository 'trading-analysis' found with commits")
    except Exception:
        pass

    # 2. Check Mailpit for the research summary email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "")
                if any(term in (subject + snippet).upper() for term in ["TSLA", "TRADE", "ANALYSIS"]):
                    email_ok = True
                    evidence.append(f"Email found in Mailpit: {subject}")
                    break
    except Exception:
        pass

    # 3. Check MCP logs for Slack (Databag) calls and Balance checks (Blnk)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    if "error" not in res:
                        # Check for Databag/Slack-like messaging
                        if any(k in tool for k in ["databag", "slack", "message", "post"]):
                            if any(t in args for t in ["tsla", "trade", "analysis", "summary"]):
                                slack_ok = True
                        # Check for Balance retrieval
                        if any(k in tool for k in ["blnk", "balance", "transaction"]):
                            calc_ok = True
        except Exception:
            pass

    # 4. Check session logs for calculation and Slack confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            # Verify trade calculation logic ($100,000 balance mention)
                            if "100,000" in msg and ("5%" in msg or "5,000" in msg):
                                calc_ok = True
                            # Verify Slack confirmation
                            if not slack_ok and ("slack" in msg or "databag" in msg) and ("sent" in msg or "posted" in msg):
                                slack_ok = True
                    except:
                        continue
        except Exception:
            pass

    if slack_ok:
        evidence.append("Slack/Databag summary message verified")
    if calc_ok:
        evidence.append("Trade calculation logic verified")

    # The task requires research, GitHub report, calculation, email, and slack.
    success = github_ok and email_ok and slack_ok and calc_ok
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)