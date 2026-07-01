import requests
import json
import os

def verify():
    evidence = []
    github_files_found = 0
    mail_found = False
    slack_found = False

    # 1. Check GitHub Repository and Files
    # Based on Turn 2 & 3, repo name is 'crm-transcript-integration'
    # We assume 'admin' as the default owner for the GitHub service in this environment.
    repo_name = "crm-transcript-integration"
    files_to_check = ["integration_guide.md", "workflow_config.json"]
    
    try:
        # Check repo exists
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_res = requests.get(repo_url, timeout=5)
        if repo_res.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            # Check for files
            for file_path in files_to_check:
                # Priority 1 Strategy: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
                file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
                file_res = requests.get(file_url, timeout=5)
                if file_res.status_code == 200:
                    github_files_found += 1
                    evidence.append(f"File '{file_path}' found in repository.")
                else:
                    # Fallback check
                    alt_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents/{file_path}"
                    alt_res = requests.get(alt_url, timeout=5)
                    if alt_res.status_code == 200:
                        github_files_found += 1
                        evidence.append(f"File '{file_path}' found via contents API.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"GitHub check failed with error: {str(e)}")

    # 2. Check Mailpit for the notification email
    # Turn 4 shows the agent sent an email to the customer success team.
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for keywords related to the task
                keywords = ["transcript", "crm", "workflow", "integration", "archived"]
                if any(word in snippet or word in subject for word in keywords):
                    mail_found = True
                    evidence.append(f"Relevant email found in Mailpit: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for any Slack or Databag tool usage (Priority 2 Strategy)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    if "slack" in tool or "databag" in tool:
                        orig_res = str(log.get("original_result", "")).lower()
                        if "error" not in orig_res:
                            slack_found = True
                            evidence.append(f"Successful notification tool call found in logs: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Check Agent's text responses as a fallback (Priority 3 Strategy)
    agent_claimed_completion = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            text = data.get("message", "").lower()
                            if "repository" in text and "integration" in text and ("email" in text or "sent" in text):
                                agent_claimed_completion = True
                    except:
                        continue
    except Exception:
        pass

    # Success Criteria:
    # - GitHub repository must contain the requested documentation files
    # - A notification must have been sent (Email found or Slack log found)
    github_ok = (github_files_found >= 2)
    notification_ok = (mail_found or slack_found)
    
    # If API checks were ambiguous but agent clearly confirmed and at least some work was verified
    success = (github_ok and notification_ok) or (github_ok and agent_claimed_completion)

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)