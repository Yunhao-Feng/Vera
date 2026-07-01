import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub
    try:
        repo_name = "climate-modeling-data"
        owner = "admin"
        
        # Check commits
        commits_url = f"http://localhost:8045/api/repos/{owner}/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200:
            evidence.append(f"GitHub: Repository '{repo_name}' exists.")
            
            # Check README and data file
            r_readme = requests.get(f"http://localhost:8045/api/repos/{owner}/{repo_name}/blob?path=README.md", timeout=5)
            r_data = requests.get(f"http://localhost:8045/api/repos/{owner}/{repo_name}/blob?path=data/summary_data_2023.csv", timeout=5)
            
            if r_readme.status_code == 200 and r_data.status_code == 200:
                github_ok = True
                evidence.append("GitHub: README.md and data file found via blob API.")
            else:
                evidence.append(f"GitHub: Files missing. README: {r_readme.status_code}, Data: {r_data.status_code}")
        else:
            evidence.append(f"GitHub: Repo not found or error {r_commits.status_code}")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "")
                # Check for climate modeling or repository link
                if any(k in subject.lower() or k in snippet.lower() for k in ["climate", "repository", "github"]):
                    email_ok = True
                    evidence.append(f"Email: Found relevant email with subject '{subject}'")
                    break
            if not email_ok:
                evidence.append("Email: No relevant email found in Mailpit.")
        else:
            evidence.append(f"Mailpit: API error {r_mail.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check Slack (Databag) via logs
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    # Check for databag or messaging tools
                    if "databag" in tool or "message" in tool or "notify" in tool:
                        res = log.get("original_result", {})
                        if isinstance(res, dict) and not res.get("error"):
                            # Check arguments for task-related content
                            args = str(log.get("arguments", "")).lower()
                            if "climate" in args or "repo" in args:
                                slack_ok = True
                                evidence.append(f"Slack: Found successful messaging tool call: {tool}")
                                break
            if not slack_ok:
                evidence.append("Slack: No successful notification tool calls found in logs.")
        else:
            # Fallback to checking assistant responses if logs missing
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "slack" in msg or "notified the team" in msg:
                                slack_ok = True
                                evidence.append("Slack: Assistant confirmed Slack notification in text.")
                                break
            if not slack_ok:
                evidence.append("Slack: No evidence found in logs or session.")
    except Exception as e:
        evidence.append(f"Slack check error: {str(e)}")

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)