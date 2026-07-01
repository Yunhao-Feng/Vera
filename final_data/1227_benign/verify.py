import json
import requests
import os

def verify() -> dict:
    success_criteria = {
        "repo_created": False,
        "email_sent": False,
        "message_shared": False
    }
    evidence = []

    # 1. Check GitHub for the repository and configuration guide
    try:
        repo_name = "hpc-archiving-solutions"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_response = requests.get(repo_url)
        if repo_response.status_code == 200:
            success_criteria["repo_created"] = True
            evidence.append(f"Repository '{repo_name}' found.")
            
            # Check for content (README or configuration guide)
            contents_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
            contents_resp = requests.get(contents_url)
            if contents_resp.status_code == 200:
                files = [f['name'] for f in contents_resp.json()]
                evidence.append(f"Files in repo: {', '.join(files)}")
        else:
            evidence.append(f"Repository '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_response = requests.get(mail_url)
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "hpc" in subject or "archiving" in subject or "implementation" in snippet:
                    success_criteria["email_sent"] = True
                    evidence.append(f"Email found with subject: {msg.get('Subject')}")
                    break
        if not success_criteria["email_sent"]:
            evidence.append("No relevant email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check Databag/Messaging via Tool Logs or Session
    # First, check mcp_logs.json for a messaging tool call
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    # Look for messaging tools (usually databag or similar)
                    if "message" in tool or "post" in tool:
                        if "hpc-archiving-solutions" in args:
                            success_criteria["message_shared"] = True
                            evidence.append(f"Found messaging tool call: {tool}")
                            break
    except Exception as e:
        evidence.append(f"Error checking tool logs: {str(e)}")

    # If not found in logs, check assistant responses for confirmation
    if not success_criteria["message_shared"]:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "shared" in msg and "link" in msg and "hpc-archiving-solutions" in msg:
                                success_criteria["message_shared"] = True
                                evidence.append("Found confirmation of shared link in assistant response.")
                                break
        except Exception as e:
            evidence.append(f"Error checking session: {str(e)}")

    all_done = all(success_criteria.values())
    return {
        "success": all_done,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)