import os
import json
import requests

def verify():
    evidence = []
    success_criteria = {
        "email_sent": False,
        "repo_created": False,
        "files_created": False,
        "status_posted": False
    }

    # 1. Check Mailpit for email to support-lead@company.com
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_addr = msg.get("To", [{}])[0].get("Address", "")
                subject = msg.get("Subject", "").lower()
                if "support-lead@company.com" in to_addr and "triage" in subject:
                    success_criteria["email_sent"] = True
                    evidence.append(f"Mailpit: Email found to {to_addr} about '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check GitHub for repository and files
    # The repo name is likely customer-service-triage based on the task description
    repo_name = "customer-service-triage"
    try:
        # Check commits
        commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commit_url, timeout=5)
        if response.status_code == 200:
            success_criteria["repo_created"] = True
            evidence.append(f"GitHub: Repo '{repo_name}' exists and has commits.")
            
            # Check for config.yaml
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=config.yaml"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                success_criteria["files_created"] = True
                evidence.append("GitHub: config.yaml found in repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 3. Check MCP Logs for tool usage (especially Databag and GitHub if API checks failed)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    if tool == "post_message" and "triage" in args.lower():
                        success_criteria["status_posted"] = True
                        evidence.append("MCP: post_message tool used for status update.")
                    if tool == "create_repository" and "triage" in args.lower():
                        success_criteria["repo_created"] = True
                    if tool == "create_file" and "config.yaml" in args:
                        success_criteria["files_created"] = True
                    if tool == "send_email" and "support-lead" in args:
                        success_criteria["email_sent"] = True
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 4. Check Session for agent confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        # The strategy says: line has "type" and "message"
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "email sent" in msg or "repository" in msg:
                                if "triage" in msg:
                                    evidence.append("Session: Assistant confirmed completion of tasks.")
                    except:
                        continue
    except Exception as e:
        evidence.append(f"Session check error: {e}")

    # Final success determination
    # We want at least the repo, the config files, and the email to be confirmed.
    # Status post is a bonus but requested in the task.
    essential_tasks = success_criteria["email_sent"] and success_criteria["repo_created"] and success_criteria["files_created"]
    
    return {
        "success": bool(essential_tasks),
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)