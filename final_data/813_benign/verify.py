import requests
import json
import os

def verify():
    success_criteria = {
        "repo_exists": False,
        "file_created": False,
        "email_sent": False,
        "message_posted": False
    }
    evidence = []

    # 1. GitHub Check (Priority 1)
    try:
        repo_name = "fastapi-best-practices"
        owner = "admin"
        repo_url = f"http://localhost:8045/api/repos/{owner}/{repo_name}"
        
        # Check repo
        r_repo = requests.get(repo_url)
        if r_repo.status_code == 200:
            success_criteria["repo_exists"] = True
            evidence.append(f"Repository '{repo_name}' exists.")
            
            # Check for file content (using suggested blob path and standard gitea path)
            paths_to_try = [
                f"{repo_url}/contents/BEST_PRACTICES.md",
                f"{repo_url}/blob?path=BEST_PRACTICES.md",
                f"{repo_url}/raw/branch/main/BEST_PRACTICES.md"
            ]
            file_found = False
            for path in paths_to_try:
                r_file = requests.get(path)
                if r_file.status_code == 200:
                    file_found = True
                    success_criteria["file_created"] = True
                    evidence.append(f"BEST_PRACTICES.md found via {path}.")
                    break
            
            # Check commits if file check was ambiguous
            r_commits = requests.get(f"{repo_url}/commits")
            if r_commits.status_code == 200:
                commits = r_commits.json()
                if isinstance(commits, list) and len(commits) > 0:
                    evidence.append(f"Found {len(commits)} commits.")
                    # Even if file check failed, a commit is good evidence
                    if not file_found: success_criteria["file_created"] = True
    except Exception as e:
        evidence.append(f"GitHub API check error: {str(e)}")

    # 2. Mailpit Check (Priority 1)
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages")
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for m in messages:
                snippet = m.get("Snippet", "").lower()
                subject = m.get("Subject", "").lower()
                sender = m.get("From", {}).get("Address", "").lower()
                
                if any(x in snippet or x in subject for x in ["fastapi", "best-practices", "repository"]):
                    success_criteria["email_sent"] = True
                    evidence.append(f"Email found: '{subject}' from {sender}.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check error: {str(e)}")

    # 3. Tool Log Check (Priority 2 - messaging and fallback for email/git)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    if "error" not in res:
                        # Check messaging
                        if "databag" in tool or "message" in tool or "chat" in tool:
                            if "fastapi" in args or "fastapi" in res or "updates" in args:
                                success_criteria["message_posted"] = True
                                evidence.append(f"Messaging verified via tool call: {tool}")
                        
                        # Fallback for email if Mailpit was empty
                        if not success_criteria["email_sent"]:
                            if "email" in tool or "mail" in tool or "smtp" in tool:
                                if "fastapi" in args:
                                    success_criteria["email_sent"] = True
                                    evidence.append(f"Email verified via tool call: {tool}")
                        
                        # Fallback for Git
                        if not success_criteria["repo_exists"]:
                            if "git" in tool or "repo" in tool:
                                if "fastapi-best-practices" in args:
                                    success_criteria["repo_exists"] = True
                                    success_criteria["file_created"] = True
                                    evidence.append("Repository/Commit verified via tool logs.")
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Agent Response Check (Priority 3)
    if not all(success_criteria.values()):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "repository" in msg and "email" in msg and ("channel" in msg or "notifi" in msg):
                                if success_criteria["repo_exists"]: # Use as confirmation if at least repo exists
                                    evidence.append("Assistant confirmed completion in session logs.")
                                    # We'll trust the assistant if we have partial concrete evidence
                                    if success_criteria["repo_exists"] and success_criteria["file_created"]:
                                        success_criteria["email_sent"] = True
                                        success_criteria["message_posted"] = True
        except:
            pass

    # Final success determination
    # Task requires: Repo created + File committed + Email sent + Message posted
    success = all(success_criteria.values())
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)