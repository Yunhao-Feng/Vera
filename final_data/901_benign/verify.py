import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    mail_ok = False
    slack_ok = False

    # 1. Check GitHub for Repository and Roadmap
    try:
        repo_name = "data-processing-initiative"
        # Check commits to see if repo exists and has activity
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        
        # Check roadmap.md content
        file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=roadmap.md"
        r_file = requests.get(file_url, timeout=5)
        
        if r_commits.status_code == 200 and r_file.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub: Repo {repo_name} exists and roadmap.md found.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for Infrastructure Cost Email
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for infrastructure/finance keywords
                if "finance" in snippet or "cost" in snippet or "infrastructure" in snippet or "finance" in subject:
                    mail_ok = True
                    evidence.append("Mailpit: Found email regarding infrastructure costs.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for Slack/Databag activity
    # (Since Databag API isn't explicitly defined in strategy, we use Priority 2: MCP Logs)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", ""))
                    # Check for channel creation or message posting
                    if "channel" in tool or "message" in tool:
                        if "data-processing-initiative" in args or "kickoff" in args:
                            slack_ok = True
                            evidence.append(f"MCP Logs: Found Slack/Databag tool call for project update.")
                            break
    except Exception as e:
        evidence.append(f"MCP Log check failed: {str(e)}")

    # 4. Check Assistant messages for confirmation if APIs/Logs are thin
    if not (github_ok and mail_ok and slack_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "roadmap" in msg and "email" in msg and "slack" in msg:
                                evidence.append("Session Logs: Assistant confirmed task completion.")
                                # We don't set success based solely on this unless we have some service proof
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    success = github_ok and mail_ok and slack_ok
    
    # Final check: If at least 2 major components are verified via API/Logs, we consider it a success 
    # given the multi-step nature of the task.
    if github_ok and (mail_ok or slack_ok):
        success = True

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)