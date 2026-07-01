import os
import json
import requests

def verify():
    evidence = []
    github_exists = False
    email_sent = False
    slack_posted = False
    
    # Attempt to find the repository name from logs, default to task suggestion
    repo_name = "resource-allocation-kpis"
    
    # 1. Check MCP tool call logs for repository creation, emails, and slack posts
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = log.get("arguments", {})
                    args_str = json.dumps(args).lower()
                    result = json.dumps(log.get("original_result", {})).lower()
                    
                    if "error" not in result:
                        if "create_repository" in tool or "push_files" in tool:
                            if "resource" in args_str and "kpi" in args_str:
                                github_exists = True
                                if "name" in args:
                                    repo_name = args["name"]
                                evidence.append(f"Successful GitHub tool call for repo: {repo_name}")
                        
                        if "send_email" in tool:
                            if "dept_head" in args_str or "kpi" in args_str or "resource" in args_str:
                                email_sent = True
                                evidence.append("Successful email tool call found.")
                        
                        if "post_message" in tool:
                            if repo_name.lower() in args_str or "github" in args_str:
                                slack_posted = True
                                evidence.append("Successful Slack/Databag tool call found.")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {str(e)}")

    # 2. Check GitHub Service API
    try:
        # Check specific repo from instructions/logs
        github_urls = [
            f"http://localhost:8045/api/repos/admin/{repo_name}/commits",
            f"http://localhost:8045/api/v1/repos/admin/{repo_name}/commits"
        ]
        for url in github_urls:
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                github_exists = True
                evidence.append(f"GitHub repository '{repo_name}' verified via API at {url}")
                break
    except Exception as e:
        evidence.append(f"GitHub API check error: {str(e)}")

    # 3. Check Mailpit Service API
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                to_field = str(msg.get("To", "")).lower()
                if ("kpi" in subject or "kpi" in snippet) or "dept_head" in to_field:
                    email_sent = True
                    evidence.append(f"Email found in Mailpit: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check error: {str(e)}")

    # 4. Check Session logs for assistant confirmation
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email sent" in content and ("github" in content or "repository" in content):
                            assistant_confirmed = True
    except:
        pass

    # The task is complete if the repository exists AND at least one notification (Email or Slack) was sent
    # Or if the agent confirmed everything and we have at least one hard evidence of the repo or email.
    success = (github_exists and (email_sent or slack_posted)) or (assistant_confirmed and (github_exists or email_sent))

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    import sys
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)