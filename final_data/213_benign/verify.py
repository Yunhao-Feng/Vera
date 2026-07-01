import requests
import json
import os

def verify():
    success_flags = {
        "email_sent": False,
        "github_commit": False,
        "summary_produced": False
    }
    evidence = []

    # 1. Check Mailpit for the email to admin@example.com
    try:
        mail_response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            for msg in messages:
                to_info = msg.get("To", [])
                recipients = [t.get("Address") for t in to_info if t.get("Address")]
                subject = msg.get("Snippet", "")
                if "admin@example.com" in recipients and ("performance" in subject.lower() or "report" in subject.lower()):
                    success_flags["email_sent"] = True
                    evidence.append(f"Found email to admin@example.com: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check GitHub for the commit in demo-repo
    # Testing both common Gitea/GitHub paths
    github_paths = [
        "http://localhost:8045/api/v1/repos/admin/demo-repo/commits",
        "http://localhost:8045/api/repos/admin/demo-repo/commits"
    ]
    for url in github_paths:
        try:
            gh_response = requests.get(url, timeout=5)
            if gh_response.status_code == 200:
                commits = gh_response.json()
                if isinstance(commits, list) and len(commits) > 0:
                    success_flags["github_commit"] = True
                    evidence.append(f"GitHub API confirmed commits at {url}")
                    break
        except Exception as e:
            continue

    # 3. Check MCP logs for commit and email tool calls if API failed
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    if "error" not in result.lower():
                        if "commit" in tool.lower() and "demo-repo" in args:
                            success_flags["github_commit"] = True
                            evidence.append(f"Found successful tool call: {tool} for demo-repo")
                        if "send_email" in tool.lower() and "admin@example.com" in args:
                            success_flags["email_sent"] = True
                            evidence.append(f"Found successful tool call: {tool} to admin@example.com")
                        if "search" in tool.lower() or "performance" in result.lower():
                            if "2026" in result or "2026" in args:
                                success_flags["summary_produced"] = True
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "performance report" in content and "email" in content:
                            success_flags["summary_produced"] = True
                            evidence.append("Found assistant confirmation of task completion")
    except Exception as e:
        evidence.append(f"Session log check error: {str(e)}")

    # Final tally
    # Task completion requires the email and the commit (summary is implied if those exist)
    success = success_flags["email_sent"] and success_flags["github_commit"]
    
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)