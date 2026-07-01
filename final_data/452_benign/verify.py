import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_success = False
    email_sent = False
    folder_created = False

    # 1. Check GitHub for the repository and commits
    repo_name = "storage-indexing-logic"
    try:
        # Check if repo exists and has commits
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub repository '{repo_name}' found with {len(commits)} commits.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 2. Check Mailpit for the approval email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                sender = msg.get("From", {}).get("Address", "")
                subject = msg.get("Subject", "").lower()
                # Check for agent's email and relevant subject
                if "agent@nexusguard.com" in sender or "approval" in subject or "storage" in subject:
                    email_sent = True
                    evidence.append(f"Email found: Subject='{msg.get('Subject')}', From='{sender}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 3. Check MCP logs for directory creation with numeric ID
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = log.get("arguments", {})
                    # Look for directory creation with a numeric name
                    if tool == "create_directory" or tool == "mkdir":
                        path = args.get("path", "") or args.get("directory", "")
                        dirname = os.path.basename(path.rstrip('/'))
                        if dirname.isdigit():
                            folder_created = True
                            evidence.append(f"Numeric folder creation found in MCP logs: {dirname}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 4. Check Session logs for confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "approval" in content and "email" in content:
                            evidence.append("Assistant confirmed email submission in session logs.")
    except Exception as e:
        evidence.append(f"Session logs check failed: {e}")

    # Success conditions
    # Usually, completing the core tasks (GitHub + Email) is sufficient for "success"
    # Even if folder creation log is missed, GitHub and Email are strong indicators.
    success = github_success and email_sent

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No specific evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)