import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub (Priority 1)
    repo_name = "org-strategy"  # Inferred from Turn 3
    try:
        # Check commits in the repository
        r = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits")
        if r.status_code == 200:
            commits = r.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Found {len(commits)} commits in repo '{repo_name}'.")
        else:
            # Fallback: check contents
            r_cont = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/contents")
            if r_cont.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub: Found contents in repo '{repo_name}'.")
    except Exception as e:
        evidence.append(f"GitHub API Error: {e}")

    # 2. Check Mailpit (Priority 1)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages")
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            for m in msgs:
                subject = m.get("Subject", "").lower()
                snippet = m.get("Snippet", "").lower()
                # Check for "report", "strategy", or "link" content
                if any(word in subject for word in ["report", "strategy", "planning"]) or "http" in snippet:
                    email_ok = True
                    evidence.append(f"Mailpit: Found email with subject '{m.get('Subject')}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API Error: {e}")

    # 3. Check Databag/Slack and MCP Logs (Priority 1 & 2)
    # Check MCP logs for successful tool calls if API checks are inconclusive
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    if "error" not in result:
                        if "databag" in tool or "slack" in tool:
                            slack_ok = True
                            evidence.append(f"MCP Logs: Successful Databag/Slack call detected ({tool}).")
                        if "github" in tool:
                            github_ok = True
                        if "email" in tool or "send_mail" in tool:
                            email_ok = True
    except Exception as e:
        evidence.append(f"MCP Log Error: {e}")

    # 4. Final Verification via Assistant Messages (Priority 3)
    if not (github_ok and email_ok and slack_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "email" in msg and "slack" in msg and "done" in msg:
                                # We trust the agent's specific confirmation in Turn 5 if logs are partially missing
                                evidence.append("Session: Assistant confirmed email and Slack update.")
                                if "report" in msg or "strategy" in msg:
                                    # If the agent says it's done and we have partial evidence, we count it
                                    pass
        except:
            pass

    # The task is considered successful if all components (GitHub, Email, Slack/Databag) are verified
    success = github_ok and email_ok and slack_ok

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    import sys
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)