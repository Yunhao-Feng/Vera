import os
import json
import requests

def verify():
    success = False
    evidence = []

    # 1. Check GitHub Repository and Commits
    repo_name = "vendor-registration-schema"
    github_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
    commits_url = f"{github_url}/commits"
    
    repo_exists = False
    commits_found = False
    try:
        repo_resp = requests.get(github_url, timeout=5)
        if repo_resp.status_code == 200:
            repo_exists = True
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200:
                commits = commits_resp.json()
                if len(commits) > 0:
                    commits_found = True
                    evidence.append(f"Found {len(commits)} commits in the repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for Email to PM
    email_sent = False
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mailpit_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "").lower()
                # Task mentions co**************y.com (likely co****************y.com or similar)
                if "company.com" in to_address or "co" in to_address:
                    subject = msg.get("Subject", "").lower()
                    if "vendor" in subject or "registration" in subject or "form" in subject:
                        email_sent = True
                        evidence.append(f"Email sent to {to_address} with subject '{msg.get('Subject')}'")
                        break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for Slack/Databag Notification and Workflow creation
    slack_notified = False
    workflow_created = False
    
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check for slack/databag notification
                    if "post" in tool.lower() or "message" in tool.lower() or "send" in tool.lower():
                        if "legal" in args.lower() or "review" in args.lower():
                            if "error" not in res.lower():
                                slack_notified = True
                    
                    # Check for multi-step workflow/schema content
                    if "commit" in tool.lower() or "push" in tool.lower() or "create" in tool.lower():
                        if "step" in args.lower() and "workflow" in args.lower():
                            workflow_created = True
                        elif "vendor" in args.lower() and "schema" in args.lower():
                            workflow_created = True

        except Exception as e:
            evidence.append(f"MCP log parsing failed: {str(e)}")

    if slack_notified:
        evidence.append("Evidence of Slack/Legal notification found in tool logs.")
    if workflow_created:
        evidence.append("Evidence of workflow/schema creation found in tool logs.")

    # 4. Final Success Condition
    # Need repo, commits, email, and either logs or tool confirmation for the Slack part
    if repo_exists and commits_found and email_sent and (slack_notified or workflow_created):
        success = True
    else:
        # Check session.jsonl as a fallback for confirmation
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "legal" in content and ("notified" in content or "sent" in content):
                                if not slack_notified:
                                    slack_notified = True
                                    evidence.append("Confirmation of legal notification found in assistant messages.")
            except:
                pass
        
        # Re-evaluate
        if repo_exists and commits_found and email_sent and (slack_notified or workflow_created):
            success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)