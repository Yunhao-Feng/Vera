import requests
import json
import os
import sys

def verify():
    evidence = []
    success = False
    
    # 1. Check Mailpit for the email sent to the dev team
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                content = msg.get("Content", {})
                headers = content.get("Headers", {})
                subject = headers.get("Subject", [""])[0]
                to_field = str(headers.get("To", [""]))
                if "dev-team@example.com" in to_field and ("header" in subject.lower() or "python" in subject.lower()):
                    evidence.append(f"Email found in Mailpit: Subject='{subject}', To='{to_field}'")
                    success = True
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check GitHub for the repository and the script
    repo_name = "python-header-utility"
    try:
        # Check if repo exists and has commits
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r_repo = requests.get(repo_url, timeout=5)
        if r_repo.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists with commits.")
            success = True
            
            # Check for add_headers.sh specifically
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/raw/add_headers.sh"
            r_file = requests.get(file_url, timeout=5)
            if r_file.status_code == 200:
                evidence.append("Found 'add_headers.sh' in the GitHub repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 3. Check MCP logs for successful tool usage
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    result = str(log.get("original_result", ""))
                    args = str(log.get("arguments", ""))
                    if "error" not in result.lower():
                        if tool == "send_email" and "dev-team@example.com" in args:
                            evidence.append("MCP logs confirm successful 'send_email' call.")
                            success = True
                        if tool in ["create_repository", "push_files", "create_file"] and repo_name in args:
                            evidence.append(f"MCP logs confirm successful '{tool}' for {repo_name}.")
                            success = True
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # 4. Check session logs for agent confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "sent" in content and "email" in content and ("repository" in content or repo_name in content):
                            evidence.append("Assistant confirmed task completion in session logs.")
                            success = True
        except Exception as e:
            evidence.append(f"Error reading session logs: {str(e)}")

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)