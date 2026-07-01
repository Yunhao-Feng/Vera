import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    im_ok = False

    # 1. Check GitHub Repository
    try:
        repo_url = "http://localhost:8045/api/repos/admin/messaging-gateway-config"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            # Check for content in the repo
            commits_url = f"{repo_url}/commits"
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                github_ok = True
                evidence.append("GitHub repository 'messaging-gateway-config' exists and has commits.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for Email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_addr = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                if "lead-engineer@example.com" in to_addr:
                    email_ok = True
                    evidence.append(f"Email sent to lead-engineer@example.com with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP Logs for IM message and tool calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Check for IM message (could be databag or similar)
                    if "messaging-gateway-config" in args and ("channel" in tool or "message" in tool):
                        if "error" not in result.lower():
                            im_ok = True
                            evidence.append(f"Found MCP tool call for IM message: {tool}")
                    
                    # If we couldn't find GitHub or Email via API, check logs as fallback
                    if not github_ok and "github" in tool and "messaging-gateway-config" in args:
                        github_ok = True
                        evidence.append("Found GitHub repo creation in MCP logs.")
                    if not email_ok and "email" in tool and "lead-engineer@example.com" in args:
                        email_ok = True
                        evidence.append("Found Email tool call in MCP logs.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # Final check of agent session if needed
    if not (github_ok and email_ok and im_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "messaging-gateway-config" in content:
                                if "shared" in content or "link" in content:
                                    im_ok = True
                                if "sent" in content and "email" in content:
                                    email_ok = True
                                if "created" in content and "repository" in content:
                                    github_ok = True
        except Exception as e:
            evidence.append(f"Error checking session logs: {e}")

    success = github_ok and email_ok and im_ok
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)