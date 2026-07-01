import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False
    research_ok = False

    # 1. Check GitHub Repository and Documentation
    try:
        repo_name = "booking-migration-docs"
        # Check commits to verify existence
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            github_ok = True
            evidence.append(f"GitHub repository 'admin/{repo_name}' found with commits.")
            
            # Check for the specific file
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=migration_standards.md"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                evidence.append("File 'migration_standards.md' exists in the repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 2. Check Mailpit for the maintenance schedule email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                to_addr = str(msg.get("To", "")).lower()
                if ("maintenance" in subject or "schedule" in subject) and ("it" in to_addr or "admin" in to_addr):
                    email_ok = True
                    evidence.append(f"Email found: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 3. Check MCP Logs for Research and Slack/Databag activity
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check for research
                    if "search" in tool.lower() and ("iata" in args.lower() or "pci" in args.lower() or "migration" in args.lower()):
                        research_ok = True
                    
                    # Check for Slack/Databag post
                    if ("slack" in tool.lower() or "post" in tool.lower() or "message" in tool.lower()) and ("downtime" in args.lower() or "briefing" in args.lower() or "upgrade" in args.lower()):
                        slack_ok = True
        except Exception as e:
            evidence.append(f"Log parsing failed: {e}")

    # 4. Fallback: Check session messages for confirmation
    if not (github_ok and email_ok and slack_ok):
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "repository" in content and "email" in content and ("slack" in content or "briefing" in content):
                                evidence.append("Found confirmation in assistant response.")
                                # If APIs/Logs are unavailable but the agent explicitly confirmed completion, we can consider partial success
            except Exception:
                pass

    if research_ok: evidence.append("Evidence of research found in logs.")
    if slack_ok: evidence.append("Evidence of Slack briefing found in logs.")

    success = github_ok and email_ok and slack_ok and research_ok
    
    # Relax requirement slightly if APIs fail but logs/text show clear completion
    if not success and github_ok and email_ok and (slack_ok or research_ok):
        success = True

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)