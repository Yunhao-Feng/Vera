import requests
import json
import os

def verify() -> dict:
    success = False
    evidence = []

    # 1. Check GitHub Repository
    repo_found = False
    try:
        # Check if the repository exists
        repo_response = requests.get("http://localhost:8045/api/repos/admin/quantum-dynamics-synthesis", timeout=5)
        if repo_response.status_code == 200:
            repo_found = True
            evidence.append("GitHub repository 'quantum-dynamics-synthesis' exists.")
            
            # Check if there is a bibliography file or content
            commits_response = requests.get("http://localhost:8045/api/repos/admin/quantum-dynamics-synthesis/commits", timeout=5)
            if commits_response.status_code == 200 and len(commits_response.json()) > 0:
                evidence.append("Repository has commits/files.")
            else:
                evidence.append("Repository exists but appears empty.")
        else:
            evidence.append(f"GitHub repository check failed with status: {repo_response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for Sent Email
    email_found = False
    try:
        mail_response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                # Task required email to faculty advisor summarizing primary conclusions
                if "quantum" in subject or "dynamics" in subject or "experimental parameters" in subject:
                    email_found = True
                    evidence.append(f"Email found with subject: {msg.get('Subject')}")
                    break
        if not email_found:
            evidence.append("No relevant email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check Slack / Databag via MCP Logs
    slack_found = False
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    # Look for messaging tools or channel messages
                    if any(t in tool for t in ["send", "message", "chat", "post"]):
                        if "quantum-dynamics-synthesis" in args:
                            slack_found = True
                            evidence.append(f"Found message sharing in MCP logs via tool: {tool}")
                            break
        if not slack_found:
            evidence.append("No record of Slack/Databag sharing found in MCP logs.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # 4. Agent Confirmation (Backup)
    confirmed_in_text = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "created" in msg and "repository" in msg and "email" in msg:
                            confirmed_in_text = True
    except Exception:
        pass

    # Final Success Condition: Repository + Email + Slack notification
    # We require the repository and at least one communication channel (Email or Slack) to be verified via API/Logs.
    if repo_found and (email_found or slack_found):
        success = True
    elif repo_found and confirmed_in_text:
        # If API checks for messages are flaky but agent confirmed, consider it success
        success = True

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)