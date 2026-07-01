import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub Repository and Script
    try:
        repo_name = "manifest-archival-automation"
        # Check commits to verify existence
        resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
        if resp.status_code == 200 and len(resp.json()) > 0:
            evidence.append(f"GitHub: Repository '{repo_name}' found with commits.")
            github_ok = True
        else:
            evidence.append(f"GitHub: Repository '{repo_name}' not found or has no commits.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the IT Director email
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                # Check recipient and content
                to_addr = msg.get("To", [{}])[0].get("Address", "").lower()
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if "it_dir" in to_addr and ("migration" in subject or "migration" in snippet):
                    email_ok = True
                    evidence.append(f"Mailpit: Found email to IT Director regarding migration plan.")
                    break
        if not email_ok:
            evidence.append("Mailpit: No matching email to IT Director found.")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for Slack/Databag notification to DBA team
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    # Check for databag/slack tools and DBA-related content
                    if any(x in tool.lower() for x in ["slack", "databag", "message"]):
                        if "dba" in args or "archival" in args or "manifest" in args:
                            slack_ok = True
                            evidence.append(f"MCP Logs: Found successful tool call to notify DBA team: {tool}")
                            break
        if not slack_ok:
            evidence.append("MCP Logs: No Slack/Databag notification to DBA team found.")
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # Final Success Condition
    # Task requires: Research (implied by content), Repo creation, Email, and Slack notification.
    success = github_ok and email_ok and slack_ok

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)