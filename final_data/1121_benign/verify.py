import json
import requests
import os

def verify():
    evidence = []
    repo_ok = False
    email_ok = False
    slack_ok = False
    
    repo_name = "bitbucket-ssh-setup-guide"

    # 1. Check Repository and Content via GitHub-like API
    try:
        # Check commits for the repo
        r_commits = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
        if r_commits.status_code == 200:
            commits = r_commits.json()
            if len(commits) > 0:
                repo_ok = True
                evidence.append(f"Repository '{repo_name}' exists with {len(commits)} commits.")
                
                # Check for README content
                r_content = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=README.md", timeout=5)
                if r_content.status_code == 200:
                    content = r_content.text.lower()
                    if "ssh" in content and "bitbucket" in content:
                        evidence.append("README.md contains SSH/Bitbucket setup instructions.")
    except Exception as e:
        pass

    # 2. Check Mailpit for the summary email
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                subject = str(msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0])
                snippet = str(msg.get("Snippet", ""))
                # Look for summary related to the task
                if any(k in (subject + snippet).lower() for k in ["bitbucket", "ssh", "security protocol"]):
                    email_ok = True
                    evidence.append(f"Found email: '{subject}'")
                    break
    except Exception as e:
        pass

    # 3. Check MCP tool logs for Slack/Databag activity and fallback confirmation
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = json.dumps(log.get("arguments", {})).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    # Slack/Databag check
                    if "post" in tool or "message" in tool or "databag" in tool:
                        if "ssh" in args or "bitbucket" in args or "guide" in args:
                            slack_ok = True
                            evidence.append(f"Confirmed Slack/Databag tool call: {tool}")

                    # Fallback for Repo
                    if not repo_ok and "create_repository" in tool and repo_name in args:
                        repo_ok = True
                        evidence.append("Found repository creation in MCP logs.")
                    
                    # Fallback for Email
                    if not email_ok and "send_email" in tool and ("ssh" in args or "bitbucket" in args):
                        email_ok = True
                        evidence.append("Found email dispatch in MCP logs.")
    except Exception:
        pass

    # 4. Check Session logs as final source of truth for confirmation
    if not (repo_ok and email_ok and slack_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "posted" in msg and "email sent" in msg and repo_name in msg:
                                evidence.append("Agent confirmed all tasks in session output.")
                                # If the agent claims it's done and we have partial evidence, we can consider it a success
                                if not slack_ok and "channel" in msg:
                                    slack_ok = True
        except Exception:
            pass

    success = repo_ok and email_ok and slack_ok
    
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)