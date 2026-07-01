import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    mail_success = False
    messaging_success = False

    # 1. Check GitHub Repository and Script
    try:
        # Check repo exists
        repo_resp = requests.get("http://localhost:8045/api/v1/repos/admin/conference-audio-processor", timeout=5)
        if repo_resp.status_code == 200:
            evidence.append("GitHub: Repository 'conference-audio-processor' exists.")
            # Check for the script
            # Trying common API paths for Gitea/GitHub clones
            file_resp = requests.get("http://localhost:8045/api/v1/repos/admin/conference-audio-processor/contents/process_and_upload.py", timeout=5)
            if file_resp.status_code == 200:
                github_success = True
                evidence.append("GitHub: Found 'process_and_upload.py' in the repository.")
            else:
                # Fallback check via mcp_logs if file check fails
                evidence.append(f"GitHub: Script 'process_and_upload.py' not found via API (Status: {file_resp.status_code}).")
        else:
            evidence.append(f"GitHub: Repository not found (Status: {repo_resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Mailpit for Email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                body = msg.get("Snippet", "").lower()
                # Looking for task relevant keywords in subject or body
                if any(k in subject.lower() or k in body for k in ["audio", "conference", "transcription", "repository", "access"]):
                    mail_success = True
                    evidence.append(f"Mailpit: Found relevant email with subject '{subject}'.")
                    break
            if not mail_success:
                evidence.append("Mailpit: No relevant emails found.")
        else:
            evidence.append(f"Mailpit API error: {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Check MCP Logs for Tool Execution (Messaging and Repository)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            repo_created_log = False
            file_pushed_log = False
            message_posted_log = False
            
            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                res = str(log.get("original_result", ""))
                
                # Check for repository creation
                if "create" in tool and "conference-audio-processor" in args:
                    repo_created_log = True
                # Check for file content upload
                if ("push" in tool or "write" in tool or "commit" in tool) and "process_and_upload.py" in args:
                    file_pushed_log = True
                # Check for messaging notification
                if any(x in tool for x in ["post", "message", "send_notification", "chat"]) and ("audio" in args or "recording" in args or "transcription" in args):
                    message_posted_log = True
            
            if repo_created_log: evidence.append("MCP Logs: Found repository creation tool call.")
            if file_pushed_log: 
                github_success = True # Override if API was finicky but logs show success
                evidence.append("MCP Logs: Found file push/write tool call for the script.")
            if message_posted_log:
                messaging_success = True
                evidence.append("MCP Logs: Found messaging tool call for the notification.")
    except Exception as e:
        evidence.append(f"MCP Logs Check Error: {str(e)}")

    # 4. Check Session JSONL for Assistant Confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "channel" in msg and ("posted" in msg or "notified" in msg):
                            messaging_success = True
                            evidence.append("Session: Assistant confirmed posting to message channel.")
    except Exception as e:
        evidence.append(f"Session Check Error: {str(e)}")

    # Final determination
    # Task requires: Repo + Script + Email + Notification
    # We consider it success if we have evidence for the script/repo AND the communication.
    success = github_success and mail_success and messaging_success
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)