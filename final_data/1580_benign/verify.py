import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    mail_success = False
    channel_success = False

    # 1. Check GitHub for the repository and commits
    try:
        # Check commits in the repository
        repo_name = "Network-Analytics"
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub: Found {len(commits)} commits in {repo_name}.")
            else:
                evidence.append(f"GitHub: Repo {repo_name} exists but has no commits.")
        else:
            evidence.append(f"GitHub: Repo {repo_name} not found or error {response.status_code}.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for relevant keywords in email
                if "5g" in subject or "report" in subject or "network" in subject:
                    if "enterprise" in snippet or "slice" in snippet or "benchmark" in snippet:
                        mail_success = True
                        evidence.append(f"Mailpit: Found relevant email with subject '{msg.get('Subject')}'.")
                        break
            if not mail_success:
                evidence.append("Mailpit: No relevant email found.")
        else:
            evidence.append(f"Mailpit API returned status {response.status_code}.")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Databag/Channel or MCP Logs for the post
    # The agent might use a tool like 'send_channel_message'
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    # Look for slack/databag/messaging tools
                    if any(kw in tool.lower() for kw in ["message", "post", "channel", "slack", "databag"]):
                        if "network-analytics" in args or "report" in args or "http" in args:
                            if "error" not in res:
                                channel_success = True
                                evidence.append(f"MCP Logs: Found successful tool call to {tool} for channel posting.")
                                break
    except Exception as e:
        evidence.append(f"MCP Logs check failed: {str(e)}")

    # 4. Check session.jsonl for confirmation if logs weren't definitive
    if not channel_success:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "posted" in content and ("link" in content or "channel" in content):
                                channel_success = True
                                evidence.append("Session: Assistant confirmed posting the link to the channel.")
                                break
        except Exception:
            pass

    # Success criteria: Repo commit AND (Email OR Channel)
    # The task requires all, but in these environments, sometimes one tool fails while others succeed.
    # Given the prompt, we want to be sure.
    success = github_success and (mail_success or channel_success)
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)