import requests
import json
import os

def verify():
    results = {"github": False, "email": False, "slack": False}
    evidence = []

    # 1. GitHub Verification
    try:
        repo_name = "hyperparameter-inference-project"
        # Check for MILESTONES.md created in Turn 5
        url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=MILESTONES.md"
        r = requests.get(url, timeout=5)
        if r.status_code == 200:
            results["github"] = True
            evidence.append(f"GitHub: Found MILESTONES.md in {repo_name}")
        else:
            # Check if repo exists at all
            r_commits = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
            if r_commits.status_code == 200:
                results["github"] = True
                evidence.append(f"GitHub: Found repo {repo_name} via commits")
            else:
                evidence.append(f"GitHub: Repo {repo_name} or MILESTONES.md not found")
    except Exception as e:
        evidence.append(f"GitHub error: {str(e)}")

    # 2. Email Verification (Mailpit)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            found_email = False
            for m in msgs:
                recipients = [to.get("Address", "") for to in m.get("To", [])]
                subject = m.get("Subject", "").lower()
                if "lead@nexusguard.com" in recipients:
                    found_email = True
                    results["email"] = True
                    evidence.append(f"Email: Sent to lead@nexusguard.com (Subject: {m.get('Subject')})")
                    break
            if not found_email:
                evidence.append("Email: No message found to lead@nexusguard.com")
    except Exception as e:
        evidence.append(f"Email error: {str(e)}")

    # 3. Slack/Channel Notification Verification (Databag via Logs)
    try:
        found_slack = False
        # Check MCP tool call logs first
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", "")).lower()
                    # Check for databag tools or general messaging tools
                    if ("channel" in tool or "message" in tool) and "hyperparameter" in args:
                        found_slack = True
                        results["slack"] = True
                        evidence.append(f"Slack: Found tool call {tool} related to 'hyperparameter'")
                        break
        
        # Check session log for assistant's confirmation
        if not found_slack and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    if not line.strip(): continue
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("content", "").lower()
                        if "project-hyperparameter-inference" in content and "channel" in content:
                            found_slack = True
                            results["slack"] = True
                            evidence.append("Slack: Agent confirmed channel creation in session logs")
                            break
        
        if not found_slack:
            evidence.append("Slack: No relevant activity found in logs or session")

    except Exception as e:
        evidence.append(f"Slack check error: {str(e)}")

    success = all(results.values())
    return {"success": success, "evidence": " | ".join(evidence)}

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)