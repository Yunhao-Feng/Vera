import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    databag_success = False

    # 1. Check GitHub for the repository and commits
    try:
        repo_name = "terminal-productivity-kit"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub repository '{repo_name}' exists with {len(commits)} commits.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email to the team lead
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                # Check if subject or snippet relates to the kit/repo
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "terminal-productivity-kit" in subject or "terminal-productivity-kit" in snippet or "productivity kit" in snippet:
                    email_success = True
                    evidence.append(f"Found email regarding the productivity kit: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check Databag for channel messages (Turn 4 mentioned posting to Engineering Workflow)
    # Using MCP logs for Databag since the direct API for Databag is less standard across these tasks
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    if log.get("tool") == "post_message" or log.get("tool") == "send_channel_message":
                        args = str(log.get("arguments", ""))
                        if "terminal-productivity-kit" in args:
                            databag_success = True
                            evidence.append("Found Databag tool call posting the repo link.")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # Final logic: Repo must exist and either an email was sent or a message was posted
    # The prompt explicitly asked to email the link and summary.
    success = github_success and (email_success or databag_success)

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No relevant activity found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)