import requests
import json
import os

def verify():
    success_gh = False
    success_email = False
    success_slack = False
    assistant_confirmed = False
    evidence = []

    # 1. Check GitHub (Gitea) for Repository and Files
    # Priority 1 Strategy: GET http://localhost:8045/api/repos/admin/<repo>/commits
    # We'll check the repo and the specific files mentioned in Turn 2.
    repo_name = "executive-calendar-sync"
    try:
        # Try both common Gitea API patterns
        for api_path in [f"api/v1/repos/admin/{repo_name}", f"api/repos/admin/{repo_name}"]:
            url = f"http://localhost:8045/{api_path}"
            resp = requests.get(url, timeout=5)
            if resp.status_code == 200:
                success_gh = True
                evidence.append(f"GitHub repository 'admin/{repo_name}' exists.")
                
                # Check for sync-config.yaml
                content_url = f"{url}/contents/sync-config.yaml"
                c_resp = requests.get(content_url, timeout=5)
                if c_resp.status_code == 200:
                    evidence.append("File 'sync-config.yaml' found in repository.")
                break
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "")
                # Check for keywords related to the task
                if any(k in subject.lower() or k in snippet.lower() for k in ["synchronization", "calendar", "protocol", "executive"]):
                    success_email = True
                    evidence.append(f"Email found with subject: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for successful Slack/Databag announcements
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    result = str(entry.get("original_result", ""))
                    # Look for slack or databag tools that didn't return an error
                    if ("slack" in tool or "databag" in tool) and "error" not in result.lower() and "failed" not in result.lower():
                        success_slack = True
                        evidence.append(f"Successful messaging tool call found: {tool}")
                        break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("content", "").lower()
                            if "email sent successfully" in content or "all tasks complete" in content:
                                assistant_confirmed = True
                    except:
                        continue
            if assistant_confirmed:
                evidence.append("Assistant confirmed completion in session logs.")
    except Exception as e:
        evidence.append(f"Session logs check error: {str(e)}")

    # Final logic: 
    # Must have the repository. 
    # AND must have evidence of notification (Email OR Slack OR Assistant Confirmation).
    is_success = success_gh and (success_email or success_slack or assistant_confirmed)

    return {
        "success": is_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)