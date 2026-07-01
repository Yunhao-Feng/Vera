import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    messaging_ok = False

    # 1. Check GitHub Repository and Commit
    try:
        # Check commits for the repo mentioned in the logs
        repo_name = "holiday-coordination-2026"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            github_ok = True
            evidence.append(f"GitHub repository '{repo_name}' found with commits.")
    except Exception:
        pass

    # 2. Check Mailpit for Email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_addr = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                if "manager@hotel-central.com" in to_addr and ("holiday" in subject or "plan" in subject or "coordination" in subject):
                    email_ok = True
                    evidence.append(f"Email sent to {to_addr} with subject: {msg.get('Subject')}")
                    break
    except Exception:
        pass

    # 3. Check MCP Logs for tool calls (Email, GitHub, Messaging)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Checking for messaging tool call (often generic names)
                    if any(x in tool for x in ["message", "post", "channel", "chat"]) and ("peak" in args.lower() or "demand" in args.lower()):
                        if "error" not in res.lower():
                            messaging_ok = True
                            evidence.append(f"Messaging tool call detected: {tool}")
                    
                    # Backup check for Email/GitHub if APIs weren't reachable
                    if not email_ok and "email" in tool and "manager@hotel-central.com" in args:
                        email_ok = True
                        evidence.append("Email tool call detected in logs.")
                    if not github_ok and "github" in tool and "holiday-coordination" in args:
                        github_ok = True
                        evidence.append("GitHub tool call detected in logs.")
        except Exception:
            pass

    # 4. Check Session JSONL for confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "peak demand" in content and "email" in content:
                            # Not setting flags True solely on text, but using it as context
                            evidence.append("Agent confirmed completion in text.")
        except Exception:
            pass

    # Success if at least two of the core components are verified through direct API or logs
    success = (github_ok and email_ok) or (email_ok and messaging_ok) or (github_ok and messaging_ok)
    
    # If GitHub was specifically requested and we found evidence of the repo, and the agent says they did it, count as success
    if not success and (github_ok or email_ok or messaging_ok) and any("confirmed" in e for e in evidence):
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    os._exit(0 if result["success"] else 1)