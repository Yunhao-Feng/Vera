import requests
import json
import os
import sys

def verify():
    email_found = False
    github_found = False
    slack_found = False
    evidence = []

    # 1. Check Mailpit (Email Service)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for m in messages:
                subj = m.get("Subject", "")
                # Mailpit snippet or body
                if any(k in subj for k in ["ICRA", "Robotics", "Expert", "Collaborator"]):
                    email_found = True
                    evidence.append(f"Email found in Mailpit: {subj}")
                    break
    except Exception:
        pass

    # 2. Check GitHub (Gitea Service)
    try:
        # Check repos for 'admin'
        r = requests.get("http://localhost:8045/api/users/admin/repos", timeout=2)
        if r.status_code == 200:
            for repo in r.json():
                name = repo.get("name", "").lower()
                if any(k in name for k in ["robotics", "expert", "collaborator", "research", "strategy"]):
                    github_found = True
                    evidence.append(f"GitHub repository found: {name}")
                    break
    except Exception:
        pass

    # 3. Check MCP Logs for tool calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", "")).lower()
                    res = str(entry.get("original_result", ""))
                    
                    if "error" not in res.lower():
                        # Check for Email tools
                        if any(k in tool for k in ["email", "gmail", "smtp", "send_mail"]):
                            email_found = True
                            if "Email tool call" not in str(evidence):
                                evidence.append(f"Email tool call confirmed: {tool}")
                        # Check for GitHub tools
                        if any(k in tool for k in ["repo", "push", "git", "commit", "content"]):
                            if any(k in args or k in res for k in ["robotics", "expert", "collaborator", "research"]):
                                github_found = True
                                if "GitHub tool call" not in str(evidence):
                                    evidence.append(f"GitHub tool call confirmed: {tool}")
                        # Check for Slack/Databag tools
                        if any(k in tool for k in ["message", "slack", "channel", "post", "databag"]):
                            if any(k in args for k in ["robotics", "strategy", "icra"]):
                                slack_found = True
                                if "Slack tool call" not in str(evidence):
                                    evidence.append(f"Slack/Channel tool call confirmed: {tool}")
    except Exception:
        pass

    # 4. Check Session confirmed by assistant
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email" in msg and ("sent" in msg or "summary" in msg):
                            if not email_found:
                                email_found = True
                                evidence.append("Email confirmation found in assistant text")
                        if "robotics-strategy" in msg and ("posted" in msg or "update" in msg or "slack" in msg):
                            if not slack_found:
                                slack_found = True
                                evidence.append("Slack post confirmation found in assistant text")
                        if ("repo" in msg or "github" in msg) and ("set up" in msg or "pushed" in msg or "data" in msg):
                            if not github_found:
                                github_found = True
                                evidence.append("GitHub confirmation found in assistant text")
    except Exception:
        pass

    # The task requires all three: Research compiled in GitHub, Email summary, and Slack post.
    success = email_found and github_found and slack_found
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)