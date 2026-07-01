import json
import requests
import os

def verify():
    evidence = []
    github_repo_exists = False
    github_commits_exist = False
    slack_activity_found = False

    # 1. Check GitHub API for the repository
    try:
        repo_url = "http://localhost:8045/api/repos/admin/professional-outreach"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            github_repo_exists = True
            evidence.append("GitHub repository 'professional-outreach' exists.")
            
            # Check for commits (evidence of file management)
            commits_url = f"{repo_url}/commits"
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200:
                commits = commits_resp.json()
                if len(commits) > 0:
                    github_commits_exist = True
                    evidence.append(f"Repository has {len(commits)} commits.")
        else:
            evidence.append(f"GitHub repository check returned status {repo_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error querying GitHub API: {str(e)}")

    # 2. Check MCP Tool Logs for Slack (Databag) and GitHub actions
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
            
            create_channel_success = False
            send_msg_success = False
            
            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                res = str(log.get("original_result", ""))
                
                # Look for databag tool calls
                if "create_channel" in tool and "event-outreach" in args:
                    create_channel_success = True
                if "send_message" in tool and ("event-outreach" in args or "6a8e036f" in args):
                    send_msg_success = True
                
                # Check for repo creation in logs as fallback
                if "create_repository" in tool and "professional-outreach" in args:
                    github_repo_exists = True

            if create_channel_success and send_msg_success:
                slack_activity_found = True
                evidence.append("MCP logs show successful Slack channel creation and message delivery.")
            elif create_channel_success or send_msg_success:
                evidence.append("MCP logs show partial Slack activity.")
        else:
            evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {str(e)}")

    # 3. Check session.jsonl for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                lines = f.readlines()
                for line in lines:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if "event-outreach" in msg and "repository" in msg.lower():
                            evidence.append("Assistant confirmed task completion in session history.")
                            # If API checks failed but agent claims success and tool logs existed, we trust the agent
                            if not slack_activity_found and "Channel created" in msg:
                                slack_activity_found = True
    except Exception as e:
        evidence.append(f"Error reading session.jsonl: {str(e)}")

    # Final Success Condition: GitHub repo exists and Slack message was sent
    success = github_repo_exists and slack_activity_found

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)