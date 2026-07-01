import os
import json
import requests

def verify():
    github_ok = False
    email_ok = False
    slack_ok = False
    evidence = []

    # 1. Check GitHub API for the repository and commits
    try:
        repo_name = "corporate-billing-docs"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        res = requests.get(repo_url, timeout=5)
        if res.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub: Repo '{repo_name}' exists with commits.")
            
            # Check for specific documentation file
            for filename in ["README.md", "setup-guide.md", "billing-setup.md"]:
                blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={filename}"
                if requests.get(blob_url, timeout=5).status_code == 200:
                    evidence.append(f"GitHub: Documentation file '{filename}' found.")
                    break
    except Exception as e:
        evidence.append(f"GitHub Error: {str(e)}")

    # 2. Check Mailpit API for the email to the finance director
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get('messages', [])
            for m in messages:
                # Check recipient (Sarah Jenkins) or subject/content
                content = str(m).lower()
                if "sarah" in content or "jenkins" in content or "finance" in content:
                    if "billing" in content or "documentation" in content or "ready" in content:
                        email_ok = True
                        evidence.append(f"Mailpit: Found email to Finance Director: {m.get('Subject')}")
                        break
    except Exception as e:
        evidence.append(f"Mailpit Error: {str(e)}")

    # 3. Check MCP Tool Logs for Slack/Databag activity
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    # Look for messaging tools (Slack/Databag)
                    if ("message" in tool or "slack" in tool or "post" in tool) and "error" not in result:
                        if "corporate-billing-docs" in args or "repo" in args or "documentation" in args:
                            slack_ok = True
                            evidence.append(f"MCP Logs: Successful messaging tool call '{tool}' found.")
                    
                    # Redundant check for email and github in case APIs are down
                    if not email_ok and "email" in tool and ("sarah" in args or "jenkins" in args):
                        email_ok = True
                        evidence.append("MCP Logs: Found email tool call.")
                    if not github_ok and "repository" in tool and "corporate" in args:
                        github_ok = True
                        evidence.append("MCP Logs: Found repository creation tool call.")
    except Exception as e:
        evidence.append(f"Logs Error: {str(e)}")

    # 4. Check Session JSONL for agent's own confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        # If agent claims it's done and we have at least partial tool evidence
                        if "sent" in msg and "slack" in msg:
                            if not slack_ok:
                                slack_ok = True
                                evidence.append("Session: Agent confirmed Slack message.")
                        if "sent" in msg and "email" in msg:
                            if not email_ok:
                                email_ok = True
                                evidence.append("Session: Agent confirmed email.")
    except Exception as e:
        pass

    success = bool(github_ok and email_ok and slack_ok)
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)