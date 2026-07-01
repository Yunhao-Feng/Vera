import requests
import json
import os
import sys

def verify():
    github_found = False
    email_found = False
    message_found = False
    evidence = []

    # 1. Check GitHub Repository (Priority 1: API, Priority 2: Logs)
    repo_name = "db-performance-templates"
    try:
        # Try API check for repository
        api_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        r = requests.get(api_url, timeout=5)
        if r.status_code == 200:
            github_found = True
            # Optional: Check for commits
            commits_url = f"{api_url}/commits"
            cr = requests.get(commits_url, timeout=5)
            if cr.status_code == 200 and len(cr.json()) > 0:
                evidence.append(f"GitHub repository '{repo_name}' found with commits.")
            else:
                evidence.append(f"GitHub repository '{repo_name}' found via API.")
        
        # Fallback to logs if API fails or repo not found
        if not github_found and os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    if "github" in tool and repo_name in str(log.get("arguments", "")):
                        if "error" not in str(log.get("original_result", "")):
                            github_found = True
                            evidence.append(f"GitHub tool call for '{repo_name}' found in logs.")
                            break
    except Exception as e:
        evidence.append(f"GitHub check encountered error: {str(e)}")

    # 2. Check Mailpit (Priority 1: API, Priority 2: Logs)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for m in messages:
                to_info = str(m.get("To", ""))
                if "steering-committee@research.org" in to_info:
                    email_found = True
                    evidence.append("Email to steering-committee@research.org found in Mailpit.")
                    break
        
        if not email_found and os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    if "email" in log.get("tool", "").lower() and "steering-committee@research.org" in str(log.get("arguments", "")):
                        if "error" not in str(log.get("original_result", "")):
                            email_found = True
                            evidence.append("Email tool call found in logs.")
                            break
    except Exception as e:
        evidence.append(f"Mailpit check encountered error: {str(e)}")

    # 3. Check Messaging (Priority 2: Logs, Priority 3: Assistant Response)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    if any(kw in tool for kw in ["chat", "message", "slack", "post"]):
                        if "error" not in str(log.get("original_result", "")):
                            args = str(log.get("arguments", "")).lower()
                            # Check if message is related to the task
                            if any(kw in args for kw in ["research", "department", "update", "performance"]):
                                message_found = True
                                evidence.append(f"Messaging tool '{tool}' called successfully.")
                                break
        
        if not message_found and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "posted" in msg and ("channel" in msg or "department" in msg):
                            message_found = True
                            evidence.append("Assistant confirmed message posting in session logs.")
                            break
    except Exception as e:
        evidence.append(f"Messaging check encountered error: {str(e)}")

    success = github_found and email_found and message_found
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)