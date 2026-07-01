import json
import requests
import os
import sys

def verify():
    github_ok = False
    email_ok = False
    slack_ok = False
    evidence = []

    # 1. Check MCP tool logs for actions
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    if "error" in result:
                        continue
                    
                    # Check GitHub roadmap creation
                    if "github" in tool and ("roadmap.md" in args or "create_file" in tool or "update_file" in tool):
                        if "roadmap" in args:
                            github_ok = True
                            evidence.append("GitHub: Roadmap file tool call found")
                    
                    # Check Email sending
                    if ("email" in tool or "mail" in tool) and "send" in tool:
                        if "roadmap" in args or "milestone" in args:
                            email_ok = True
                            evidence.append("Email: Send email tool call found")
                            
                    # Check Slack/Databag message
                    if ("databag" in tool or "slack" in tool) and ("message" in tool or "add" in tool):
                        if "roadmap" in args or "http" in args:
                            slack_ok = True
                            evidence.append("Slack: Databag message tool call found")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # 2. Check Mailpit API for sent email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "roadmap" in subject or "roadmap" in snippet or "milestone" in subject:
                    email_ok = True
                    evidence.append(f"Mailpit: Roadmap email found (Subject: {msg.get('Subject')})")
                    break
    except Exception:
        pass

    # 3. Check GitHub API for the roadmap file
    try:
        # Check repos for admin
        r_repos = requests.get("http://localhost:8045/api/v1/user/repos", timeout=2)
        if r_repos.status_code == 200:
            for repo in r_repos.json():
                full_name = repo.get("full_name")
                # Look for ROADMAP.md in any of the admin's repos
                r_file = requests.get(f"http://localhost:8045/api/v1/repos/{full_name}/contents/ROADMAP.md", timeout=2)
                if r_file.status_code == 200:
                    github_ok = True
                    evidence.append(f"GitHub: ROADMAP.md found in {full_name}")
                    break
    except Exception:
        pass

    # 4. Check Agent session response if status is unclear
    if not (github_ok and email_ok and slack_ok):
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "roadmap" in msg and ("done" in msg or "sent" in msg or "completed" in msg):
                                if "roadmap.md" in msg or "github" in msg: github_ok = True
                                if "email" in msg: email_ok = True
                                if "slack" in msg or "databag" in msg: slack_ok = True
                                evidence.append("Agent: Assistant message confirmed completion")
            except Exception:
                pass

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)