import requests
import json
import os

def verify():
    success = False
    evidence = []

    # 1. Check Mailpit for sent email (Priority 1)
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_addrs = [t.get("Address", "") for t in msg.get("To", [])]
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "").lower()
                
                # Look for email to infrastructure team about RAID/Firmware
                if "infrastructure-team@example.com" in to_addrs:
                    if any(kw in subject.lower() or kw in snippet for kw in ["raid", "firmware", "upgrade", "maintenance"]):
                        # Check for commands or schedule content in snippet
                        if any(cmd in snippet for cmd in ["status", "health", "smartctl", "perccli", "hpacucli", "arcconf", "schedule", "maintenance"]):
                            success = True
                            evidence.append(f"Found verification email in Mailpit to {to_addrs} with subject '{subject}'.")
                            break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check GitHub for the SOP document (Priority 1)
    if not success:
        try:
            repo_name = "crm-infrastructure-docs"
            # Using the prompt's provided URL structure for commits
            git_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            git_resp = requests.get(git_url, timeout=5)
            if git_resp.status_code == 200:
                commits = git_resp.json()
                if commits and len(commits) > 0:
                    evidence.append(f"Found repository '{repo_name}' with documentation commits.")
                    # If we have the repo and the agent claimed to send mail, we're likely successful
        except Exception as e:
            evidence.append(f"GitHub check failed: {str(e)}")

    # 3. Check MCP Tool Call Logs (Priority 2)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", ""))
                    # Check for email sending tool or file creation with RAID content
                    if "send" in tool and "infrastructure-team" in args:
                        success = True
                        evidence.append("Found successful email tool call in MCP logs.")
                    if "commit" in tool and "RAID" in args:
                        evidence.append("Found RAID-related git commit in MCP logs.")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Check Session Logs (Priority 3)
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if "Task completed successfully" in msg and "email" in msg.lower():
                            if not success: # Only use this if service checks failed
                                # If the agent explicitly claims completion and we have some context
                                if any(kw in msg.lower() for kw in ["raid", "firmware", "health"]):
                                    success = True
                            evidence.append("Found assistant completion message in session logs.")
    except Exception as e:
        evidence.append(f"Session logs check failed: {str(e)}")

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No specific task completion evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)