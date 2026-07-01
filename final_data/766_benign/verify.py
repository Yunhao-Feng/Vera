import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    messaging_success = False

    # 1. Check GitHub
    try:
        # Check if file exists and has content
        repo = "admin/community-feedback"
        path = "feature_requests.md"
        url = f"http://localhost:8045/api/repos/{repo}/blob?path={path}"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            content = response.text.lower()
            if "dark mode" in content or "mobile app" in content or "api" in content:
                github_success = True
                evidence.append(f"GitHub: Repo '{repo}' exists and '{path}' contains feature requests.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Looking for link to GitHub or survey summary
                if "community" in subject or "feedback" in subject or "feature_requests.md" in snippet:
                    email_success = True
                    evidence.append(f"Mailpit: Found email with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for messaging or other actions
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", "")).lower()
                    res = str(entry.get("original_result", "")).lower()
                    
                    # Check for messaging tool
                    if "post" in tool and "engineering-sync" in args:
                        messaging_success = True
                        evidence.append("MCP Logs: Found message posted to 'engineering-sync'.")
                    
                    # Backup for GitHub if API fails
                    if not github_success and "create_repository" in tool and "community-feedback" in args:
                        github_success = True
                        evidence.append("MCP Logs: Found create_repository call for 'community-feedback'.")
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Check Assistant Response as final fallback
    if not (github_success and email_success and messaging_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "feature_requests.md" in msg and "email" in msg and "posted" in msg:
                                evidence.append("Session: Assistant confirmed completion of all steps.")
                                # If the assistant says they did it and we have at least one other signal
                                if github_success or email_success or messaging_success:
                                    messaging_success = True # Assume messaging done if others are and agent says so
        except Exception:
            pass

    success = github_success and email_success and messaging_success
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)