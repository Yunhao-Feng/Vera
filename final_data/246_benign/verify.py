import requests
import json
import os

def verify():
    evidence = []
    repo_created = False
    email_sent = False
    message_posted = False

    # 1. Check GitHub for the repository
    try:
        repo_name = "healthcare-standards-python"
        # Using the provided Priority 1 URL structure
        repo_commits_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}/commits"
        response = requests.get(repo_commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                repo_created = True
                evidence.append(f"GitHub repository '{repo_name}' found with {len(commits)} commits.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                to_address = msg.get('To', [{}])[0].get('Address', '')
                subject = msg.get('Subject', '').lower()
                # Check for clinical-data@example.com and relevant content
                if "clinical-data@example.com" in to_address:
                    email_sent = True
                    evidence.append(f"Email to clinical-data@example.com found (Subject: {subject}).")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP Logs for tool calls (Repository, Email, and Messaging)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                res = str(log.get("original_result", ""))
                
                # Check for channel message posting
                if "message" in tool.lower() or "channel" in tool.lower():
                    if repo_name in args or "http" in args:
                        message_posted = True
                        evidence.append(f"Found messaging tool call: {tool}")
                
                # Fallback for email/repo if API check failed but tool logs exist
                if not repo_created and "repo" in tool.lower() and repo_name in args:
                    repo_created = True
                    evidence.append(f"Found repository creation tool call: {tool}")
                if not email_sent and "email" in tool.lower() and "clinical-data" in args:
                    email_sent = True
                    evidence.append(f"Found email tool call: {tool}")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {e}")

    # 4. Check Session JSONL for confirmation
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "task completed" in content or ("email" in content and "repository" in content):
                            assistant_confirmed = True
    except Exception as e:
        evidence.append(f"Error reading session.jsonl: {e}")

    # Final success criteria
    # The task requires: Research (implied by repo), Repo creation, Email, and Message posting.
    success = repo_created and email_sent and (message_posted or assistant_confirmed)

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)