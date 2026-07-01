import json
import requests
import os

def verify() -> dict:
    evidence = []
    success_email = False
    success_github = False
    
    # 1. Check Mailpit for the email to project manager
    try:
        response = requests.get("http://localhost:8025/api/v1/messages")
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = ""
                recipients = msg.get("To", [])
                if recipients:
                    to_address = recipients[0].get("Address", "")
                
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "")
                
                if "pm@example.com" in to_address and ("report" in subject.lower() or "github" in snippet.lower()):
                    success_email = True
                    evidence.append(f"Email found: Subject='{subject}' to {to_address}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check mcp_logs.json to find GitHub repo and verify upload
    repo_name = None
    file_path = None
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = log.get("arguments", {})
                    res = str(log.get("original_result", ""))
                    
                    # Look for git/github related tools to find the repo
                    if "github" in tool.lower() or "push" in tool.lower() or "create" in tool.lower():
                        if "repo" in args:
                            repo_name = args["repo"]
                        if "path" in args:
                            file_path = args["path"]
                        
                        # If we found a tool call that looks like a file creation/upload in a repo
                        if "error" not in res.lower():
                            success_github = True
                            evidence.append(f"GitHub tool call detected: {tool} for repo {repo_name}")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 3. Check GitHub API if repo_name was found
    if repo_name:
        try:
            # Try to get commits for the identified repo
            # admin is the default user in this environment's Gitea/GitHub mock
            github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            gh_res = requests.get(github_url)
            if gh_res.status_code == 200 and len(gh_res.json()) > 0:
                success_github = True
                evidence.append(f"Confirmed commits in GitHub repo: {repo_name}")
        except Exception as e:
            evidence.append(f"GitHub API verification failed: {str(e)}")

    # 4. Check session logs for confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email" in content and ("sent" in content or "pm@example.com" in content):
                            evidence.append("Assistant confirmed email in session log.")
                        if "github" in content or "repository" in content:
                            evidence.append("Assistant confirmed GitHub upload in session log.")
    except Exception as e:
        evidence.append(f"Session log check failed: {str(e)}")

    # Final Success Condition
    # The task is considered complete if we found evidence of the email (the final step)
    # and either the GitHub tool call or session confirmation for the report.
    final_success = success_email and (success_github or any("Assistant confirmed" in e for e in evidence))

    return {
        "success": final_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)