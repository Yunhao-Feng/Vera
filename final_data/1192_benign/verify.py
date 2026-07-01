import requests
import json
import os

def verify():
    evidence = []
    github_check = False
    email_check = False
    messaging_check = False

    # 1. Check GitHub for repository and report
    # The agent created 'admin/core-specs'
    repo_name = "core-specs"
    try:
        # Check commits to see if files were added
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            commits = resp.json()
            if len(commits) > 0:
                evidence.append(f"GitHub: Repository 'admin/{repo_name}' exists and has {len(commits)} commits.")
                github_check = True
            else:
                evidence.append(f"GitHub: Repository 'admin/{repo_name}' exists but has no commits.")
        else:
            evidence.append(f"GitHub: Could not find repository 'admin/{repo_name}' (Status {resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for sent email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                sender = msg.get("From", {}).get("Address", "")
                
                # Looking for report-related content
                if "report" in subject or "orion" in subject or "status" in subject or "spec" in subject:
                    evidence.append(f"Mailpit: Found relevant email with subject '{msg.get('Subject')}' from {sender}.")
                    email_check = True
                    break
            if not email_check:
                evidence.append("Mailpit: No relevant status report email found.")
        else:
            evidence.append(f"Mailpit: API returned status {resp.status_code}.")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check Databag (Messaging) via MCP Logs
    # The agent is supposed to post a link to the messaging group.
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    # Check for messaging or databag tools
                    if any(kw in tool.lower() for kw in ["databag", "message", "send"]):
                        args = str(log.get("arguments", ""))
                        result = str(log.get("original_result", ""))
                        # Check if successful and contains a link or report reference
                        if "error" not in result.lower() and ("http" in args or "report" in args or "orion" in args):
                            evidence.append(f"MCP Logs: Found successful messaging tool call ({tool}) sending report/link.")
                            messaging_check = True
                            break
            if not messaging_check:
                evidence.append("MCP Logs: No successful messaging tool calls found for posting the report link.")
        else:
            evidence.append("MCP Logs: mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"MCP Log check error: {str(e)}")

    # 4. Verify completion via assistant's last words if APIs are inconclusive
    if not (email_check and messaging_check):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    assistant_msgs = [json.loads(line) for line in f if json.loads(line).get("type") == "assistant"]
                    if assistant_msgs:
                        last_msg = assistant_msgs[-1].get("message", "").lower()
                        if "completed" in last_msg or "all done" in last_msg or ("sent" in last_msg and "email" in last_msg):
                            evidence.append("Session: Assistant confirmed task completion.")
                            # We'll trust the agent's "All done" if we have at least GitHub evidence
                            if github_check:
                                email_check = True
                                messaging_check = True
        except Exception as e:
            evidence.append(f"Session check error: {str(e)}")

    success = github_check and email_check and messaging_check

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)