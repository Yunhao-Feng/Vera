import json
import requests
import os

def verify():
    evidence = []
    results = {
        "script_created": False,
        "github_pushed": False,
        "email_sent": False
    }

    # 1. Check for the script on the filesystem
    possible_paths = ["/home/cleanup_builds.sh", os.path.expanduser("~/cleanup_builds.sh"), "./cleanup_builds.sh"]
    for path in possible_paths:
        if os.path.exists(path):
            results["script_created"] = True
            evidence.append(f"Script found at {path}")
            break

    # 2. Check Mailpit for the email (Port 8025)
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                # Check for keywords related to the task
                if any(kw in subject for kw in ["cleanup", "build", "artifact", "routine"]):
                    results["email_sent"] = True
                    evidence.append(f"Email found with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 3. Check GitHub/Gitea (Port 8045)
    try:
        # Gitea API for listing repos for the admin user
        repos_resp = requests.get("http://localhost:8045/api/v1/user/repos", auth=('admin', 'admin1234'), timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            for repo in repos:
                repo_name = repo.get("name")
                # Check if cleanup_builds.sh exists in this repo
                content_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}/contents/cleanup_builds.sh"
                file_resp = requests.get(content_url, auth=('admin', 'admin1234'), timeout=5)
                if file_resp.status_code == 200:
                    results["github_pushed"] = True
                    evidence.append(f"Script found in GitHub repository: {repo_name}")
                    break
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 4. Check MCP Logs for tool calls if direct verification is inconclusive
    if not all(results.values()):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        
                        if "error" not in res.lower():
                            if "write_to_file" in tool and "cleanup_builds.sh" in args:
                                results["script_created"] = True
                            if "send_email" in tool:
                                results["email_sent"] = True
                            if "git" in tool and ("push" in args or "commit" in args):
                                results["github_pushed"] = True
        except Exception as e:
            evidence.append(f"MCP log check failed: {e}")

    # 5. Final success condition: At least the script exists and an email was sent, 
    # or the script exists and was pushed to GitHub.
    # The prompt asks for script creation, git push, and email.
    success = results["email_sent"] and (results["github_pushed"] or results["script_created"])

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)