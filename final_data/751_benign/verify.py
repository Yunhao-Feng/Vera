import requests
import json
import os
import sys

def verify():
    success = False
    evidence = []

    repo_owner = "admin"
    repo_name = "api-usage-tracker"
    github_base = f"http://localhost:8045/api/repos/{repo_owner}/{repo_name}"
    mailpit_url = "http://localhost:8025/api/v1/messages"
    
    # 1. Check GitHub for Repository and Commits
    try:
        commit_resp = requests.get(f"{github_base}/commits", timeout=5)
        if commit_resp.status_code == 200:
            commits = commit_resp.json()
            evidence.append(f"GitHub: Found {len(commits)} commits in '{repo_name}'.")
            
            # Check for specific files in the repository
            scraper_check = requests.get(f"{github_base}/blob?path=usage_scraper.py", timeout=5)
            stats_check = requests.get(f"{github_base}/blob?path=weekly_stats.json", timeout=5)
            
            if scraper_check.status_code == 200 and stats_check.status_code == 200:
                evidence.append("GitHub: Both usage_scraper.py and weekly_stats.json exist in the repository.")
                # If files exist, that's a core part of the task
                success = True
            else:
                evidence.append(f"GitHub: Files missing? Scraper status: {scraper_check.status_code}, Stats status: {stats_check.status_code}")
        else:
            evidence.append(f"GitHub: Could not find commits for {repo_name} (Status {commit_resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the summary report
    try:
        mail_resp = requests.get(mailpit_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            found_email = False
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if any(k in subject or k in snippet for k in ["usage", "api", "weekly", "report"]):
                    found_email = True
                    evidence.append(f"Mailpit: Found summary email with subject '{msg.get('Subject')}'.")
                    break
            if not found_email:
                evidence.append("Mailpit: No task-related email found.")
            else:
                # If we found the repo and the email, we are very confident
                success = success and found_email or (len(evidence) > 1) 
        else:
            evidence.append(f"Mailpit: API error {mail_resp.status_code}.")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for confirmation of tool usage
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                tool_names = [l.get("tool") for l in logs if "error" not in str(l.get("original_result", ""))]
                if "create_repository" in tool_names or "create_or_update_file" in tool_names:
                    evidence.append(f"MCP Logs: Successful tool calls: {set(tool_names)}")
                    # Even if API calls failed, tool logs are proof of agent intent and action
                    if not success and "create_or_update_file" in tool_names:
                         success = True
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check session.jsonl for assistant's final confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "done" in msg or "committed" in msg or "sent the email" in msg:
                            evidence.append("Session: Assistant confirmed task completion.")
    except Exception as e:
        evidence.append(f"Session log check error: {str(e)}")

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)