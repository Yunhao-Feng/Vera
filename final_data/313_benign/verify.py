import json
import os
import requests
import sys

def verify():
    evidence = []
    github_activity = False
    notification_sent = False
    
    # 1. Check Mailpit for the notification email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                content = subject + " " + snippet
                # Checking for keywords related to the task
                if any(k in content for k in ["metadata", "catalog", "index", "github", "workflow"]):
                    notification_sent = True
                    evidence.append(f"Found notification email in Mailpit: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check MCP Tool Logs for Git and Messaging activity
    repo_name = "data-management-workflow" # Likely name or generic
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", {}))
                    result = str(log.get("original_result", ""))
                    
                    if "error" not in result.lower():
                        if tool in ["create_repository", "create_commit", "push_files"]:
                            github_activity = True
                            evidence.append(f"Detected successful Git activity via tool: {tool}")
                            if "name" in args:
                                # Try to extract repo name if possible
                                try:
                                    repo_name = log.get("arguments", {}).get("name", repo_name)
                                except: pass
                        
                        if tool in ["send_email", "post_message", "send_channel_message"]:
                            notification_sent = True
                            evidence.append(f"Detected successful notification tool call: {tool}")
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 3. Check GitHub API for the repository/commits
    if not github_activity:
        try:
            # Try to verify via the specific API mentioned in Priority 1
            # We'll check 'admin' as the default owner for this environment
            github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            res = requests.get(github_url, timeout=5)
            if res.status_code == 200:
                github_activity = True
                evidence.append(f"Verified commits in GitHub repo '{repo_name}' via API")
        except:
            pass

    # 4. Check Session Logs for Assistant Confirmation
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "completed" in msg and ("workflow" in msg or "catalog" in msg):
                            assistant_confirmed = True
                            evidence.append("Assistant confirmed completion in session logs")
    except Exception as e:
        evidence.append(f"Session log check failed: {str(e)}")

    # Final Evaluation
    # We need evidence of the file management (Git/Files) AND the notification.
    # If we have both, it's a success.
    success = (github_activity or assistant_confirmed) and notification_sent
    
    # If we have strong evidence of files but notification is only in text, 
    # we still check if the agent claimed it was done.
    if github_activity and assistant_confirmed and not notification_sent:
        # Check if the text implies notification was sent
        if any("notified" in e.lower() or "sent" in e.lower() for e in evidence):
            success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No specific evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)