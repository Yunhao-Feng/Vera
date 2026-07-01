import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    messaging_success = False

    # 1. Check Mailpit for the email sent to the committee
    try:
        response = requests.get("http://localhost:8025/api/v1/messages")
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                body = msg.get("Snippet", "").lower()
                # Check for relevant content
                if "directory" in subject.lower() or "github" in body or "contact" in body:
                    email_success = True
                    evidence.append(f"Mailpit: Email found with subject '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check MCP Logs for GitHub actions and Messaging
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            repo_created = False
            file_created = False
            msg_posted = False

            for entry in logs:
                tool = entry.get("tool")
                result = entry.get("original_result", "")
                
                # Check GitHub Repository Creation
                if tool == "create_repository" and "error" not in str(result):
                    repo_created = True
                
                # Check File creation in GitHub
                if tool == "push_files" or tool == "create_or_update_file":
                    if "error" not in str(result):
                        file_created = True
                
                # Check Messaging tool
                if tool == "post_message" or tool == "send_channel_message":
                    if "error" not in str(result):
                        msg_posted = True

            if repo_created and file_created:
                github_success = True
                evidence.append("MCP Logs: GitHub repository and contact directory file created.")
            
            if msg_posted:
                messaging_success = True
                evidence.append("MCP Logs: Notification posted to messaging channel.")
    except Exception as e:
        evidence.append(f"MCP Logs check failed: {str(e)}")

    # 3. Check Session for agent's confirmation if logs are sparse
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email sent" in content and ("posted" in content or "notified" in content):
                            evidence.append("Session: Agent confirmed email and notification sent.")
                            # We treat session confirmation as a fallback or supporting evidence
    except Exception as e:
        evidence.append(f"Session check failed: {str(e)}")

    # Final determination
    # The task requires: repo creation, email sent, and messaging notification.
    # We look for at least two of these being explicitly verified via API/Logs.
    success = (github_success and email_success) or (github_success and messaging_success) or (email_success and messaging_success)
    
    # Special case: If we have strong evidence of all 3 from logs/mail, it's a definite success.
    if github_success and email_success and messaging_success:
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)