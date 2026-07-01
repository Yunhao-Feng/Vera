import requests
import json
import os

def verify():
    success_flags = {
        "repo_updated": False,
        "slack_notified": False,
        "email_sent": False
    }
    evidence = []

    # 1. Check GitHub for repo and commits
    try:
        repo_name = "airline-booking"
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                success_flags["repo_updated"] = True
                evidence.append(f"Found {len(commits)} commits in {repo_name} repo.")
            else:
                evidence.append(f"Repo {repo_name} exists but has no commits.")
        else:
            evidence.append(f"GitHub API returned status {response.status_code} for repo {repo_name}.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the summary email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "seating" in subject or "loyalty" in subject or "seating" in snippet:
                    success_flags["email_sent"] = True
                    evidence.append(f"Found email with subject: {msg.get('Subject')}")
                    break
        else:
            evidence.append(f"Mailpit API returned status {response.status_code}.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP Logs for Databag/Slack notification
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    # Look for databag or similar tool usage
                    if "databag" in tool or "slack" in tool or "message" in tool:
                        args = str(log.get("arguments", "")).lower()
                        if "seating" in args or "tier" in args or "allocation" in args:
                            success_flags["slack_notified"] = True
                            evidence.append(f"Found MCP tool call to {tool} with relevant seating info.")
                            break
        
        # If not found in tool logs, check session.jsonl for assistant confirmation
        if not success_flags["slack_notified"] and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if ("posted" in msg or "notified" in msg) and ("channel" in msg or "slack" in msg):
                                success_flags["slack_notified"] = True
                                evidence.append("Assistant confirmed posting to Slack/channel in session logs.")
                                break
                    except:
                        continue
    except Exception as e:
        evidence.append(f"Error checking logs: {e}")

    success = all(success_flags.values())
    
    # If partial success, we check if repo was updated as that's the core task
    # However, standard verification requires all parts.
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)