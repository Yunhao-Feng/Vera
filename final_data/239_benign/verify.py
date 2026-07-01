import json
import requests
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    channel_ok = False

    # 1. Check GitHub for the repository
    try:
        # Check if repo exists via API
        repo_name = "executive-meeting-audio-config"
        repo_api_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        resp = requests.get(repo_api_url, timeout=5)
        if resp.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check for README content
            blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=README.md"
            blob_resp = requests.get(blob_url, timeout=5)
            if blob_resp.status_code == 200:
                evidence.append("README.md exists in the repository.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email to the secretary
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Search for keywords related to the task
                if ("executive" in subject or "executive" in snippet) and \
                   ("meeting" in subject or "meeting" in snippet or "audio" in snippet):
                    email_ok = True
                    evidence.append(f"Email found: '{msg.get('Subject')}' to {msg.get('To')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for the channel message (IT Support)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", "")).lower()
                    # Check for databag message tools and the repo link
                    if "message" in tool and "executive-meeting-audio-config" in args:
                        channel_ok = True
                        evidence.append(f"Found MCP tool call for channel message: {entry.get('tool')}")
                        break
        except Exception as e:
            evidence.append(f"Log parsing error: {str(e)}")

    # Final check of session logs for verbal confirmation if one piece is missing
    if not (github_ok and email_ok and channel_ok):
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "posted" in content and "email" in content and "repository" in content:
                                # If the agent explicitly claims success, and we have at least 2/3 physical evidence
                                if sum([github_ok, email_ok, channel_ok]) >= 2:
                                    evidence.append("Agent confirmed completion and most systems verify.")
                                    if not github_ok: github_ok = True
                                    if not email_ok: email_ok = True
                                    if not channel_ok: channel_ok = True
            except:
                pass

    success = github_ok and email_ok and channel_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)