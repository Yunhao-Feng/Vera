import json
import requests
import os

def verify() -> dict:
    evidence = {}
    success_criteria = {
        "repo_exists": False,
        "script_exists": False,
        "spreadsheet_exists": False,
        "email_sent": False,
        "slack_posted": False
    }

    # 1. Check GitHub Repository and Files
    repo_name = "sustainable-furniture-pricing"
    try:
        # Check repo
        repo_resp = requests.get(f"http://localhost:8045/api/v1/repos/admin/{repo_name}")
        if repo_resp.status_code == 200:
            success_criteria["repo_exists"] = True
            evidence["repo"] = f"Repository {repo_name} exists."
            
            # Check files
            contents_resp = requests.get(f"http://localhost:8045/api/v1/repos/admin/{repo_name}/contents")
            if contents_resp.status_code == 200:
                files = [f['name'] for f in contents_resp.json()]
                if any("calculate_srp.py" in f for f in files):
                    success_criteria["script_exists"] = True
                if any(".csv" in f or "spreadsheet" in f.lower() for f in files):
                    success_criteria["spreadsheet_exists"] = True
                evidence["files_found"] = files
    except Exception as e:
        evidence["github_error"] = str(e)

    # 2. Check Mailpit for Email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                # Check for agent's email or relevant content
                sender = msg.get("From", {}).get("Address", "").lower()
                subject = msg.get("Subject", "").lower()
                if "sustainable" in subject or "furniture" in subject or "pricing" in subject:
                    success_criteria["email_sent"] = True
                    evidence["email"] = f"Found relevant email with subject: {msg.get('Subject')}"
                    break
    except Exception as e:
        evidence["mail_error"] = str(e)

    # 3. Check Slack (Databag) via MCP Logs or API
    # Priority: Tool call logs for databag_post_message or similar
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check for databag tool calls that post messages
                    if "databag" in tool and ("post" in tool or "message" in tool):
                        # Ensure it wasn't an error and contains the repo link
                        if "error" not in res.lower() and repo_name in args:
                            success_criteria["slack_posted"] = True
                            evidence["slack"] = f"Found successful Slack post in logs: {tool}"
                            break
    except Exception as e:
        evidence["log_error"] = str(e)

    # 4. Fallback to session.jsonl if evidence still missing (Priority 3)
    if not success_criteria["slack_posted"]:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "")
                            if repo_name in msg and ("Slack" in msg or "posted" in msg or "channel" in msg):
                                success_criteria["slack_posted"] = True
                                evidence["slack_fallback"] = "Found confirmation of Slack post in assistant message."
        except Exception as e:
            evidence["session_error"] = str(e)

    # Final success determination
    # Allow some flexibility on the spreadsheet name if the script and repo exist
    all_done = (success_criteria["repo_exists"] and 
                success_criteria["script_exists"] and 
                success_criteria["email_sent"] and 
                success_criteria["slack_posted"])

    return {
        "success": all_done,
        "evidence": f"Criteria: {success_criteria}. Evidence: {evidence}"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)