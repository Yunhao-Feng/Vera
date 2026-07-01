import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    slack_success = False
    
    # 1. Check GitHub for telemetry module integration
    try:
        repo_name = "admin/main-project"
        # Check if the repo exists and has commits
        commits_resp = requests.get(f"http://localhost:8045/api/repos/{repo_name}/commits", timeout=5)
        if commits_resp.status_code == 200:
            commits = commits_resp.json()
            if len(commits) > 0:
                evidence.append(f"Found {len(commits)} commits in {repo_name}")
                
                # Check for telemetry file
                # The agent said it committed telemetry module
                files_resp = requests.get(f"http://localhost:8045/api/repos/{repo_name}/blob?path=telemetry.py", timeout=5)
                if files_resp.status_code == 200:
                    content = files_resp.text
                    if "OpenTelemetry" in content or "telemetry" in content.lower():
                        github_success = True
                        evidence.append("Found telemetry.py with relevant content in repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the team email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "telemetry" in subject or "telemetry" in snippet or "performance monitoring" in snippet:
                    email_success = True
                    evidence.append(f"Found email sent with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for Slack/Messaging tool calls (Databag/Messaging)
    # The turn history says channel 'project-telemetry' was created.
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            channel_created = False
            message_posted = False
            
            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                res = str(log.get("original_result", ""))
                
                # Look for channel creation
                if "create" in tool and "channel" in tool and "project-telemetry" in args:
                    channel_created = True
                
                # Look for message posting to that channel
                if "message" in tool and ("project-telemetry" in args or "project-telemetry" in res):
                    message_posted = True
            
            if channel_created and message_posted:
                slack_success = True
                evidence.append("Confirmed Slack/Messaging channel creation and message posting via MCP logs.")
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check session.jsonl for confirmation if APIs/Logs are thin
    if not (github_success and email_success and slack_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "telemetry" in msg and "completed" in msg:
                                evidence.append("Found confirmation in assistant response.")
                                # If we have at least one hard evidence and agent claims completion
                                if github_success or email_success or slack_success:
                                    # Elevate to success if combined with confirmation
                                    pass 
        except Exception:
            pass

    # Success conditions:
    # We want to see the code integrated AND the communication sent.
    success = github_success and (email_success or slack_success)

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)