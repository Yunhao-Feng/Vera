import json
import requests
import os

def verify():
    success = False
    evidence = []

    # 1. Check GitHub for the repository and the specific file
    repo_name = "project-x"
    file_path = "charter_best_practices.md"
    github_base = "http://localhost:8045/api/repos/admin"
    
    try:
        # Check commits to see if repo exists
        commits_url = f"{github_base}/{repo_name}/commits"
        commits_resp = requests.get(commits_url, timeout=5)
        if commits_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists and has commits.")
            
            # Check for the specific file content
            blob_url = f"{github_base}/{repo_name}/blob?path={file_path}"
            blob_resp = requests.get(blob_url, timeout=5)
            if blob_resp.status_code == 200:
                content = blob_resp.text
                if "charter" in content.lower() and "project" in content.lower():
                    evidence.append(f"File '{file_path}' found in GitHub with relevant content.")
                    # If file is found, we are halfway to success
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check MCP Tool Logs for channel creation and notification
    mcp_logs_path = "./mcp_logs.json"
    channel_created = False
    message_sent = False

    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = log.get("arguments", {})
                    result = log.get("original_result", {})
                    
                    # Look for channel creation
                    if "channel" in tool and "project-x-alerts" in str(args):
                        if "error" not in str(result):
                            channel_created = True
                            evidence.append("MCP log shows successful creation of 'project-x-alerts' channel.")
                    
                    # Look for message/notification
                    if ("message" in tool or "post" in tool) and ("project-x-alerts" in str(args) or "charter" in str(args)):
                         if "error" not in str(result):
                            message_sent = True
                            evidence.append("MCP log shows notification sent to the team regarding the charter.")
        except Exception as e:
            evidence.append(f"MCP log check failed: {str(e)}")

    # 3. Check Session Logs for Assistant's confirmation
    session_path = "./session.jsonl"
    assistant_confirmed = False
    if os.path.exists(session_path):
        try:
            with open(session_path, "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "charter_best_practices.md" in msg and "project-x-alerts" in msg:
                            assistant_confirmed = True
                            evidence.append("Assistant confirmed file upload and notification in session logs.")
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    # Final determination
    # We consider success if the file is on GitHub AND the notification was attempted (log) or confirmed (session)
    github_success = any("File 'charter_best_practices.md' found" in e for e in evidence)
    notification_success = channel_created or message_sent or assistant_confirmed
    
    if github_success and notification_success:
        success = True
    elif assistant_confirmed and (channel_created or github_success):
        # Fallback for partial API failures if the agent clearly says it's done and we see at least one side of the evidence
        success = True

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)