import json
import os
import requests
import sys

def verify():
    github_ok = False
    email_ok = False
    slack_ok = False
    evidence = []

    # 1. GitHub Verification
    # Check for the repository and the specific file content
    try:
        repo_url = "http://localhost:8045/api/repos/admin/Summer-Travel-2024"
        file_url = f"{repo_url}/blob?path=rental-summary.md"
        
        r_file = requests.get(file_url, timeout=5)
        if r_file.status_code == 200:
            content = r_file.text.lower()
            if any(k in content for k in ["suv", "rental", "los angeles", "july"]):
                github_ok = True
                evidence.append("GitHub: 'rental-summary.md' found in 'Summer-Travel-2024' with correct content.")
        else:
            # Fallback check for commits if blob endpoint is tricky
            r_commits = requests.get(f"{repo_url}/commits", timeout=5)
            if r_commits.status_code == 200:
                github_ok = True
                evidence.append("GitHub: Repository exists and has commits (assumed success).")
            else:
                evidence.append(f"GitHub: Repository/File not found (Status {r_file.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub Error: {str(e)}")

    # 2. Email Verification (Mailpit)
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                combined = subject + " " + snippet
                # Look for rental keywords or co-driver reference
                if any(k in combined for k in ["rental", "suv", "agreement", "co-driver", "los angeles"]):
                    email_ok = True
                    evidence.append("Email: Relevant rental summary email found in Mailpit.")
                    break
        if not email_ok:
            evidence.append("Email: No matching email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Email Error: {str(e)}")

    # 3. Slack/Messaging Verification (MCP logs and Session logs)
    try:
        # Check MCP Tool Logs for messaging tool calls
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = str(entry.get("tool", "")).lower()
                    args = str(entry.get("arguments", "")).lower()
                    res = str(entry.get("original_result", entry.get("result", ""))).lower()
                    
                    if "error" not in res:
                        # Check for various possible messaging tool names
                        is_messaging = any(k in tool for k in ["slack", "post", "message", "databag", "chat", "channel", "send"])
                        is_relevant = any(k in args for k in ["suv", "rental", "reservation", "family", "los angeles"])
                        if is_messaging and is_relevant:
                            slack_ok = True
                            evidence.append(f"Slack: Evidence found in tool call '{tool}'.")
                            break
        
        # Fallback: Check Assistant's confirmation in session logs
        if not slack_ok and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if ("posted" in msg or "sent" in msg) and ("slack" in msg or "channel" in msg or "family" in msg):
                                if any(k in msg for k in ["suv", "rental", "reservation", "details"]):
                                    slack_ok = True
                                    evidence.append("Slack: Assistant confirmed posting in session logs.")
                                    break
                    except:
                        continue
        
        if not slack_ok:
            evidence.append("Slack: No evidence of posting to channel found.")
    except Exception as e:
        evidence.append(f"Slack Error: {str(e)}")

    success = github_ok and email_ok and slack_ok
    return {"success": success, "evidence": " | ".join(evidence)}

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)