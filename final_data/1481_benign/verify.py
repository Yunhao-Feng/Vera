import requests
import json
import os

def verify():
    success_git = False
    success_email = False
    success_slack = False
    evidence = []

    # 1. Check GitHub repository and file
    # Based on the strategy provided: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
    try:
        repo_name = "crm-migration-strategy"
        file_path = "migration_plan.md"
        # Try the provided strategy URL
        git_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        resp = requests.get(git_url, timeout=5)
        if resp.status_code == 200:
            success_git = True
            evidence.append(f"GitHub: Found {file_path} in {repo_name}.")
        else:
            # Fallback check for the repo existence generally
            repo_api_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            resp_commits = requests.get(repo_api_url, timeout=5)
            if resp_commits.status_code == 200:
                success_git = True
                evidence.append(f"GitHub: Found commits in {repo_name}.")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Email (Mailpit)
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mailpit_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0].lower()
                snippet = msg.get("Snippet", "").lower()
                if "migration" in subject or "crm" in subject or "migration" in snippet:
                    success_email = True
                    evidence.append(f"Email: Found migration email with subject '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Check Slack Notification (via Tool Logs or Session)
    # Priority 2: Check MCP Tool Logs for message-sending actions
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    # Look for tools that send/post messages (excluding searches)
                    if any(kw in tool for kw in ["send", "post", "create_message"]) and "search" not in tool:
                        if "migration" in args or "crm" in args or "sales" in args:
                            success_slack = True
                            evidence.append(f"Slack/Logs: Found tool call '{tool}' with migration content.")
                            break
    except Exception as e:
        evidence.append(f"Logs Check Error: {str(e)}")

    # Priority 3: Check Assistant's confirmation in session.jsonl if logs are inconclusive
    if not success_slack:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "slack" in msg and ("sent" in msg or "notified" in msg) and ("migration" in msg or "summary" in msg):
                                success_slack = True
                                evidence.append("Slack/Session: Assistant confirmed notifying sales team.")
                                break
        except Exception as e:
            evidence.append(f"Session Check Error: {str(e)}")

    # Aggregate success - Task requires research/repo, Slack notification, and Email.
    # We consider it success if we have evidence for the core components.
    final_success = success_git and success_email and success_slack

    return {
        "success": final_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)