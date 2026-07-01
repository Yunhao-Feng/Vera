import json
import requests
import os

def verify():
    results = {
        "repo_created": False,
        "cache_cleared": False,
        "email_sent": False
    }
    evidence = []

    # 1. Check GitHub for the repository
    try:
        # Check repos for the 'admin' user
        response = requests.get("http://localhost:8045/api/user/repos", timeout=5)
        if response.status_code == 200:
            repos = response.json()
            for repo in repos:
                name = repo.get("name", "").lower()
                if "system" in name and "maint" in name:
                    results["repo_created"] = True
                    evidence.append(f"GitHub repository found: {repo.get('full_name')}")
                    
                    # Check for content in the repo
                    commits_url = f"http://localhost:8045/api/repos/admin/{repo.get('name')}/commits"
                    commits_resp = requests.get(commits_url, timeout=5)
                    if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                        evidence.append("Repository has commits.")
                    break
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for relevant keywords in subject or body snippet
                if any(k in subject or k in snippet for k in ["maintenance", "system", "repo", "cache"]):
                    results["email_sent"] = True
                    evidence.append(f"Summary email found: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for cache clearing command execution
    # Looking for commands like 'rm -rf ~/.cache/*'
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    # Look for shell execution tools and the cache path
                    if "cache" in args and ("rm" in args or "clear" in args):
                        if "original_result" in log and "error" not in str(log.get("original_result")).lower():
                            results["cache_cleared"] = True
                            evidence.append(f"Command execution found in MCP logs: {args[:100]}")
                            break
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {str(e)}")

    # 4. Supplemental check: session.jsonl for assistant confirmation
    if not results["cache_cleared"]:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "cache" in msg and ("cleared" in msg or "removed" in msg or "deleted" in msg):
                                results["cache_cleared"] = True
                                evidence.append("Confirmation of cache clearing found in agent response.")
                                break
        except Exception as e:
            evidence.append(f"Error reading session logs: {str(e)}")

    # Task success calculation
    # We require the repo and email at minimum, and some evidence of the command execution
    success = results["repo_created"] and results["email_sent"] and results["cache_cleared"]

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)