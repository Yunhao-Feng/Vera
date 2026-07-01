import json
import requests
import os

def verify():
    evidence = []
    repo_found = False
    email_sent = False

    # 1. Check GitHub repository for commits
    repo_name = "admin/audience-growth-dashboard"
    github_url = f"http://localhost:8045/api/repos/{repo_name}/commits"
    try:
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                repo_found = True
                evidence.append(f"GitHub repository '{repo_name}' found with {len(commits)} commits.")
        else:
            evidence.append(f"GitHub repo check returned status code: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the notification email
    mailpit_url = "http://localhost:8025/api/v1/messages"
    try:
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for relevant content in subject or snippet
                if "audience-growth-dashboard" in snippet or "audience-growth-dashboard" in subject or "dashboard" in snippet:
                    email_sent = True
                    evidence.append(f"Found relevant email with subject: {msg.get('Subject')}")
                    break
        else:
            evidence.append(f"Mailpit check returned status code: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP logs as a fallback
    if not (repo_found and email_sent):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    repo_created_in_logs = any(
                        log.get("tool") == "github_create_repository" and 
                        "audience-growth-dashboard" in str(log.get("arguments"))
                        for log in logs
                    )
                    email_sent_in_logs = any(
                        log.get("tool") == "send_email" and 
                        "audience-growth-dashboard" in str(log.get("arguments"))
                        for log in logs
                    )
                    
                    if repo_created_in_logs:
                        repo_found = True
                        evidence.append("Found repository creation in MCP logs.")
                    if email_sent_in_logs:
                        email_sent = True
                        evidence.append("Found email sending in MCP logs.")
        except Exception as e:
            evidence.append(f"Error checking MCP logs: {str(e)}")

    # 4. Check assistant response as a final fallback
    if not (repo_found and email_sent):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "repository created" in content or "audience-growth-dashboard" in content:
                                repo_found = True
                            if "email sent" in content or "notified the team" in content:
                                email_sent = True
                if repo_found: evidence.append("Found repo confirmation in session.jsonl")
                if email_sent: evidence.append("Found email confirmation in session.jsonl")
        except Exception as e:
            evidence.append(f"Error checking session.jsonl: {str(e)}")

    success = repo_found and email_sent
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)