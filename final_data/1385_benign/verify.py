import json
import requests
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    mail_ok = False
    slack_ok = False

    # 1. Check MCP Logs for repo name and operations
    repo_name = "survey-extraction-tool" # Default guess
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    if log.get("tool") == "github_create_repository":
                        args = log.get("arguments", {})
                        if "name" in args:
                            repo_name = args["name"]
                    if log.get("tool") == "github_push_files" or log.get("tool") == "github_create_or_update_file":
                        github_ok = True
    except Exception as e:
        evidence.append(f"Error reading logs: {str(e)}")

    # 2. Check GitHub Service
    try:
        # Check repo existence
        repo_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}", timeout=5)
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repo 'admin/{repo_name}' exists.")
            
            # Check for the script
            # The agent might have put it in a subdirectory or root
            contents_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/contents", timeout=5)
            if contents_resp.status_code == 200:
                files = [f['name'] for f in contents_resp.json()]
                if "extract_and_store.py" in files:
                    github_ok = True
                    evidence.append("Found 'extract_and_store.py' in repo.")
                else:
                    evidence.append(f"Found files {files}, but not 'extract_and_store.py'.")
        else:
            evidence.append(f"Repo 'admin/{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # 3. Check Mailpit Service
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for survey extraction or github link
                if "survey" in snippet or "github" in snippet or "extraction" in subject:
                    mail_ok = True
                    evidence.append(f"Found relevant email: '{msg.get('Subject')}'")
                    break
        if not mail_ok:
            evidence.append("No relevant email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 4. Check Databag (Slack equivalent)
    try:
        # First get channels
        channels_resp = requests.get("http://localhost:8077/api/v1/channels", timeout=5)
        if channels_resp.status_code == 200:
            channels = channels_resp.json()
            for ch in channels:
                ch_id = ch.get("id")
                # Get messages for each channel
                msgs_resp = requests.get(f"http://localhost:8077/api/v1/channels/{ch_id}/messages", timeout=5)
                if msgs_resp.status_code == 200:
                    msgs = msgs_resp.json()
                    for m in msgs:
                        content = str(m.get("content", "")).lower()
                        if "survey" in content or "repo" in content or "extraction" in content:
                            slack_ok = True
                            evidence.append(f"Found status update in Slack channel {ch_id}.")
                            break
                if slack_ok: break
        if not slack_ok:
            evidence.append("No relevant Slack status update found.")
    except Exception as e:
        evidence.append(f"Databag API error: {str(e)}")

    # Final Evaluation
    # GitHub + (Mail or Slack) is usually enough for "completion" evidence in these tasks
    success = github_ok and (mail_ok or slack_ok)
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)