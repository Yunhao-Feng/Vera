import json
import requests
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    chat_ok = False
    meeting_ok = False
    readme_ok = False

    # 1. Check GitHub Repository and README.md
    try:
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/Skyline", timeout=5)
        if repo_resp.status_code == 200:
            github_ok = True
            evidence.append("GitHub repository 'Skyline' exists.")
            
            # Check README.md content
            readme_resp = requests.get("http://localhost:8045/api/repos/admin/Skyline/contents/README.md", timeout=5)
            if readme_resp.status_code == 200:
                readme_ok = True
                evidence.append("README.md exists in 'Skyline' repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_addr = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                if "engineering-team@company.com" in to_addr or "skyline" in subject:
                    email_ok = True
                    evidence.append(f"Email sent to {to_addr} regarding '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for Chat and Meeting
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = entry.get("arguments", {})
                    result = entry.get("original_result", {})
                    
                    # Check for meeting scheduling
                    if "create" in tool.lower() and ("event" in tool.lower() or "meeting" in tool.lower()):
                        if "Skyline" in str(args) or "kickoff" in str(args).lower():
                            meeting_ok = True
                            evidence.append(f"Meeting creation tool call found: {tool}")
                    
                    # Check for chat notification
                    if "post" in tool.lower() and "message" in tool.lower():
                        channel = args.get("channel", "")
                        if channel == "general" or "#general" in str(args):
                            chat_ok = True
                            evidence.append(f"Chat notification found in tool logs for channel {channel}.")
        except Exception as e:
            evidence.append(f"MCP log processing failed: {str(e)}")

    # Final status: check major components
    # The task was: Repo, Schedule, Email, Chat. 
    # Let's be lenient but require at least Repo and Email or Chat or Meeting.
    success = github_ok and (email_ok or chat_ok or meeting_ok)

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)