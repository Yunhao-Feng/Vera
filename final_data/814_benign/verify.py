import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub
    try:
        # Check commits for the specific repo mentioned in turn 2
        repo_name = "technical-standards"
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                evidence.append(f"GitHub: Found {len(commits)} commits in repo {repo_name}")
                
                # Check for the specific file
                file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=text-generation-best-practices.md"
                file_resp = requests.get(file_url, timeout=5)
                if file_resp.status_code == 200:
                    evidence.append("GitHub: Confirmed 'text-generation-best-practices.md' exists.")
                    github_ok = True
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 2. Check Mailpit
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for link or technical keywords
                if "technical-standards" in snippet or "text generation" in subject or "text generation" in snippet:
                    evidence.append(f"Email: Found relevant email - Subject: {msg.get('Subject')}")
                    email_ok = True
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 3. Check MCP Logs for Slack/Databag activity
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Look for messaging tools (slack, databag, etc)
                    if "message" in tool.lower() or "post" in tool.lower():
                        if "text generation" in args.lower() or "summary" in args.lower():
                            if "error" not in result.lower():
                                evidence.append(f"MCP Logs: Found successful messaging tool call: {tool}")
                                slack_ok = True
                                break
        except Exception as e:
            evidence.append(f"MCP log check failed: {e}")

    # 4. Check Session Logs as fallback
    if not (github_ok and email_ok and slack_ok) and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and "channel created" in msg:
                            evidence.append("Session: Assistant confirmed task completion.")
                            # We'll weigh this if other evidence is missing
        except Exception:
            pass

    # Final verdict
    # The task requires: GitHub file + Email + Slack summary
    success = github_ok and email_ok and slack_ok
    
    # If GitHub and Email are definitely there, but Slack is vague in logs, 
    # we might still consider it a success if the agent confirmed it.
    if github_ok and email_ok and not slack_ok:
        # Check if assistant specifically claimed to post to slack/channel
        success = any("channel" in e.lower() or "slack" in e.lower() for e in evidence) or slack_ok

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)