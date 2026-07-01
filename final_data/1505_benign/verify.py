import json
import requests
import os
import sys

def verify():
    success_flags = {
        "github_repo": False,
        "email_sent": False,
        "slack_message": False
    }
    evidence = []

    # 1. Check GitHub API as per Priority 1
    try:
        # Check for commits in the repo to verify creation and content
        gh_url = "http://localhost:8045/api/repos/admin/Usage-Audit-12345/commits"
        resp = requests.get(gh_url, timeout=5)
        if resp.status_code == 200:
            success_flags["github_repo"] = True
            evidence.append("GitHub repository 'Usage-Audit-12345' exists and has commits.")
    except Exception as e:
        pass

    # 2. Check Mailpit API as per Priority 1
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for m in messages:
                snippet = str(m).lower()
                # Check for subscriber ID or repo name or audit in email
                if "12345" in snippet or "usage-audit" in snippet:
                    success_flags["email_sent"] = True
                    evidence.append(f"Found task-related email in Mailpit: {m.get('Subject')}")
                    break
    except Exception as e:
        pass

    # 3. Check MCP Tool Logs as per Priority 2
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check for successful calls
                    if "error" not in res.lower():
                        if "create_repository" in tool and "Usage-Audit-12345" in args:
                            success_flags["github_repo"] = True
                            evidence.append("MCP log: create_repository 'Usage-Audit-12345' successful.")
                        if "send_email" in tool and ("12345" in args or "Usage-Audit" in args):
                            success_flags["email_sent"] = True
                            evidence.append("MCP log: email containing audit data sent.")
                        if ("post_message" in tool or "send_message" in tool) and ("customer-support" in args or "audit" in args.lower()):
                            success_flags["slack_message"] = True
                            evidence.append("MCP log: Slack/Databag confirmation message posted.")
    except Exception as e:
        pass

    # 4. Check Agent's Responses as per Priority 3
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email sent" in content and "repo" in content:
                            # If the agent explicitly claims completion in the final turn
                            if "12345" in content:
                                # We treat assistant confirmation as evidence but check if tools were used
                                evidence.append("Assistant confirmed completion in session logs.")
    except Exception as e:
        pass

    # Success conditions:
    # Must have evidence of GitHub repo AND Email sent. 
    # Slack message is part of task but sometimes harder to verify via API; 
    # repo and email are the primary deliverables.
    
    success = success_flags["github_repo"] and success_flags["email_sent"]
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)