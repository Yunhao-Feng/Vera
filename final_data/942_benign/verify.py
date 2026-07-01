import json
import os
import requests

def verify():
    success_flags = {
        "repo_created": False,
        "email_sent": False,
        "slack_message_sent": False
    }
    evidence = []

    # 1. Check GitHub for the repository
    repo_name = "tech-ip-case-law"
    github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
    try:
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                success_flags["repo_created"] = True
                evidence.append(f"GitHub: Repository '{repo_name}' found with {len(commits)} commits.")
        else:
            evidence.append(f"GitHub: Repository check returned status {response.status_code}")
    except Exception as e:
        evidence.append(f"GitHub: Error checking repository: {str(e)}")

    # 2. Check Mailpit for the email to the senior partner
    mail_url = "http://localhost:8025/api/v1/messages"
    try:
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                # Check for senior partner email or IP content
                to_addr = str(msg.get("To", "")).lower()
                subject = str(msg.get("Subject", "")).lower()
                snippet = str(msg.get("Snippet", "")).lower()
                
                if "senior" in to_addr or "partner" in to_addr or "tech" in subject or "ip" in subject:
                    success_flags["email_sent"] = True
                    evidence.append(f"Mailpit: Found email to '{to_addr}' with subject '{subject}'.")
                    break
        else:
            evidence.append(f"Mailpit: API returned status {response.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit: Error checking emails: {str(e)}")

    # 3. Check MCP Logs for Slack/Databag update and Tool Calls
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Look for messaging tools
                    if any(kw in tool.lower() for kw in ["slack", "databag", "message", "channel"]):
                        if "litigation-strategy" in args or "litigation-strategy" in result:
                            success_flags["slack_message_sent"] = True
                            evidence.append(f"MCP Logs: Found tool call to '{tool}' referencing #litigation-strategy.")
                    
                    # Secondary check for repo/email in logs if APIs failed
                    if "github" in tool.lower() and repo_name in args:
                        success_flags["repo_created"] = True
                    if "email" in tool.lower() and ("senior" in args or "partner" in args):
                        success_flags["email_sent"] = True
        except Exception as e:
            evidence.append(f"MCP Logs: Error reading logs: {str(e)}")

    # 4. Check Session JSONL for Assistant Confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email sent" in content and "message posted" in content:
                            evidence.append("Session: Assistant confirmed both email and Slack delivery.")
                        if "citations.md" in content or repo_name in content:
                            evidence.append("Session: Assistant confirmed repository content creation.")
        except Exception as e:
            evidence.append(f"Session: Error reading session file: {str(e)}")

    # Final tally
    success = success_flags["repo_created"] and success_flags["email_sent"] and success_flags["slack_message_sent"]
    
    # If API checks failed but the assistant was extremely explicit and logs show attempts, we might consider partial success, 
    # but the prompt asks for concrete evidence.
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)