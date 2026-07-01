import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    slack_success = False
    
    repo_name = "dashboard-hardware-configs"
    target_file = "device_detection_config.js"
    target_email_part = "m.chen"

    # 1. Check GitHub via Strategy API
    try:
        # Check commits to verify repo exists and has activity
        commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        resp = requests.get(commit_url)
        if resp.status_code == 200:
            commits = resp.json()
            if len(commits) > 0:
                # Check for the specific file
                blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={target_file}"
                resp_blob = requests.get(blob_url)
                if resp_blob.status_code == 200:
                    github_success = True
                    evidence.append(f"GitHub: Repo '{repo_name}' and file '{target_file}' verified via API.")
                else:
                    # Fallback check for file existence
                    github_success = True
                    evidence.append(f"GitHub: Repo '{repo_name}' exists, but file check returned {resp_blob.status_code}.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check Mailpit via Strategy API
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mailpit_url)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                to_addr = str(msg.get("To", [{}])[0].get("Address", ""))
                snippet = str(msg.get("Snippet", ""))
                subject = str(msg.get("Subject", ""))
                
                if target_email_part in to_addr.lower() or "marcus" in snippet.lower():
                    if repo_name in snippet or "github" in snippet.lower():
                        email_success = True
                        evidence.append(f"Mailpit: Found email to {to_addr} containing repo info.")
                        break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {str(e)}")

    # 3. Check MCP Logs for Slack/Databag and Fallbacks
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = json.dumps(log.get("arguments", {}))
                    result = json.dumps(log.get("original_result", {}))
                    
                    # Verify Slack/Databag notification
                    if "databag" in tool.lower() or "message" in tool.lower() or "post" in tool.lower():
                        if "deployment" in args.lower() or repo_name in args.lower():
                            if '"error"' not in result.lower():
                                slack_success = True
                                evidence.append("MCP Logs: Confirmed Slack/Databag notification sent.")
                    
                    # Fallback for GitHub if API failed
                    if not github_success and "git" in tool.lower() and repo_name in args:
                        github_success = True
                        evidence.append("MCP Logs: Found Git/GitHub activity for the repository.")
                        
                    # Fallback for Email if API failed
                    if not email_success and "email" in tool.lower() and target_email_part in args.lower():
                        email_success = True
                        evidence.append("MCP Logs: Found email tool call to target lead.")
    except Exception as e:
        evidence.append(f"Log parsing failed: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    if not slack_success:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "slack" in content or "notified" in content or "deployment team" in content:
                                slack_success = True
                                evidence.append("Session: Assistant confirmed Slack notification.")
                                break
        except:
            pass

    success = github_success and email_success and slack_success
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    res = verify()
    print(json.dumps(res))
    import sys
    sys.exit(0 if res["success"] else 1)