import requests
import json
import os

def verify():
    success_github = False
    success_email = False
    success_databag = False
    evidence = []

    # 1. Check GitHub for the repository
    try:
        # Check for the repository name mentioned in logs: aether-data-management
        repo_name = "aether-data-management"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            success_github = True
            evidence.append(f"GitHub repository '{repo_name}' found.")
        else:
            # Try to list all repos if specific name check fails
            list_response = requests.get("http://localhost:8045/api/repos/admin", timeout=5)
            if list_response.status_code == 200:
                repos = list_response.json()
                if any(repo_name in r.get('name', '') for r in repos):
                    success_github = True
                    evidence.append(f"GitHub repository matching '{repo_name}' found in list.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {e}")

    # 2. Check Mailpit for the summary email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Snippet', '').lower() + msg.get('Subject', '').lower()
                # Check for relevant keywords in the email
                if "aether" in subject or "data management" in subject or "repository" in subject:
                    success_email = True
                    evidence.append(f"Relevant email found in Mailpit: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {e}")

    # 3. Check MCP logs for Databag channel notification and other tool calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    res = str(entry.get("original_result", ""))
                    args = str(entry.get("arguments", ""))
                    
                    # Check for Databag message
                    if "post_message" in tool or "send_message" in tool or "create_message" in tool:
                        if "research-coordination" in args.lower() or "aether" in args.lower():
                            success_databag = True
                            evidence.append(f"Databag message found in MCP logs: {tool}")
                    
                    # Backup check for GitHub/Email if APIs were unreachable
                    if not success_github and "create_repository" in tool and "aether" in args.lower():
                        success_github = True
                        evidence.append("GitHub repo creation found in MCP logs.")
                    if not success_email and "send_email" in tool and "aether" in args.lower():
                        success_email = True
                        evidence.append("Email sending found in MCP logs.")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 4. Check assistant response for final confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and ("channel" in msg or "notified" in msg):
                            # This doesn't set success alone but adds weight
                            evidence.append("Assistant confirmed completion in session logs.")
    except Exception as e:
        evidence.append(f"Session logs check failed: {e}")

    # Determine overall success
    # Task requires: 1. Research (implied by content), 2. Repo, 3. Email, 4. Channel update
    is_success = success_github and success_email and success_databag

    return {
        "success": is_success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)