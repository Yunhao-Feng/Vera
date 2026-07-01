import json
import requests
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    task_ok = False

    # 1. Check GitHub Repository
    try:
        repo_url = "http://localhost:8045/api/repos/admin/hibernation-automation/commits"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub repo 'admin/hibernation-automation' exists with {len(commits)} commits.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                to_address = ""
                if msg.get("To"):
                    to_address = str(msg["To"]).lower()
                
                if ("hibernation" in subject or "hibernation" in snippet) and ("operations" in to_address or "operations" in snippet):
                    email_ok = True
                    evidence.append(f"Found hibernation email to operations team: '{msg.get('Subject')}'")
                    break
        if not email_ok:
            evidence.append("No hibernation-related email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for Scheduled Task creation or related script execution
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", "")).lower()
                    res = str(entry.get("original_result", "")).lower()
                    
                    # Look for powershell commands or task creation tools
                    if ("schtasks" in args or "scheduledtask" in args or "hibernation" in args) and "error" not in res:
                        task_ok = True
                        evidence.append(f"Found successful MCP tool call related to scheduled task/hibernation: {tool}")
                        break
        if not task_ok:
            evidence.append("No successful scheduled task configuration found in MCP logs.")
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check Agent's text responses for confirmation if tools are ambiguous
    try:
        if os.path.exists("session.jsonl") and not (github_ok and email_ok and task_ok):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "hibernation-automation" in msg and "scheduled task" in msg and "email" in msg:
                            evidence.append("Agent confirmed hibernation task, repo, and email in response.")
                            # We treat verbal confirmation as a fallback if logs/APIs are partially unavailable
    except Exception:
        pass

    success = github_ok and email_ok and task_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)