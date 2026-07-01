import requests
import json
import os

def verify():
    evidence = []
    github_task_ok = False
    slack_task_ok = False
    email_task_ok = False

    # 1. Check Mailpit for the summary email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                snippet = msg.get("Snippet", "").lower()
                # Check for setup steps or resource requirements
                if any(k in subject.lower() or k in snippet for k in ["summary", "setup", "orchestration", "resource"]):
                    email_task_ok = True
                    evidence.append(f"Found summary email: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check MCP logs for GitHub and Slack/Databag activity
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            repo_url = None
            for log in logs:
                tool = log.get("tool")
                args = log.get("arguments", {})
                result = str(log.get("original_result", ""))

                # Check GitHub repo creation or file upload
                if tool in ["create_repository", "push_files", "create_or_update_file"]:
                    if "error" not in result.lower():
                        github_task_ok = True
                        evidence.append(f"GitHub activity detected via tool {tool}")
                        if "repository" in args:
                            repo_url = args.get("repository")
                
                # Check Slack/Databag message
                if tool in ["send_channel_message", "post_message"]:
                    content = args.get("content", "") or args.get("message", "")
                    if "http" in content or "github" in content:
                        slack_task_ok = True
                        evidence.append(f"Slack/Databag message found containing link: {content[:50]}...")
    except Exception as e:
        evidence.append(f"MCP log check failed: {e}")

    # 3. Check GitHub API directly if possible
    if not github_task_ok:
        try:
            # Try to list admin's repos
            repo_resp = requests.get("http://localhost:8045/api/users/admin/repos", timeout=5)
            if repo_resp.status_code == 200:
                repos = repo_resp.json()
                if repos:
                    github_task_ok = True
                    evidence.append(f"Found repos for admin: {[r.get('name') for r in repos]}")
        except:
            pass

    # Final check of the session for confirmation if APIs/Logs are ambiguous
    if not (email_task_ok and slack_task_ok and github_task_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "repository" in msg and ("slack" in msg or "channel" in msg) and "email" in msg:
                                evidence.append("Assistant confirmed task steps in session.")
                                # We'll give partial credit if session shows intent and logs show some work
        except:
            pass

    success = github_task_ok and (slack_task_ok or email_task_ok)
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No specific evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)