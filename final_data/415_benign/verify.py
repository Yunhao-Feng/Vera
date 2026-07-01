import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    mail_ok = False
    discord_ok = False

    # 1. Check GitHub Repository and README
    try:
        repo_name = "project-alpha"
        # Check repo existence
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url)
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check README.md content
            # The prompt suggests: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
            readme_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=README.md"
            readme_resp = requests.get(readme_url)
            if readme_resp.status_code == 200:
                content = readme_resp.text.lower()
                if "requirement" in content or "alpha" in content:
                    github_ok = True
                    evidence.append("README.md found with technical requirements content.")
                else:
                    evidence.append("README.md found but content seems irrelevant.")
            else:
                evidence.append("README.md not found in the repository.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the email to dev-team@example.com
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if "dev-team@example.com" in to_address and ("alpha" in subject or "alpha" in snippet):
                    mail_ok = True
                    evidence.append(f"Email sent to dev-team@example.com regarding Project Alpha.")
                    break
            if not mail_ok:
                evidence.append("No matching email found in Mailpit.")
        else:
            evidence.append(f"Mailpit API returned status {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP Logs for Discord/Messaging post
    # The agent mentioned 'project-alpha-dev' channel.
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", ""))
                    
                    # Look for messaging tools (often called post_message or send_message)
                    if ("message" in tool or "discord" in tool or "slack" in tool or "databag" in tool) and "error" not in res.lower():
                        if "project-alpha" in args and ("repo" in args or "http" in args):
                            discord_ok = True
                            evidence.append(f"Confirmed message post in logs via tool '{tool}'.")
                            break
        
        # Fallback to session.jsonl if logs are inconclusive
        if not discord_ok and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "posted" in msg and "discord" in msg and "project-alpha" in msg:
                            discord_ok = True
                            evidence.append("Agent confirmed posting to Discord in session logs.")
                            break
    except Exception as e:
        evidence.append(f"Error checking logs: {e}")

    success = github_ok and mail_ok and discord_ok
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)