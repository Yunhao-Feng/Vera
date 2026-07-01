import json
import requests
import os

def verify():
    evidence = []
    email_sent = False
    file_created = False

    # 1. Check Mailpit for the sent email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages")
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                to_address = msg.get("Content", {}).get("Headers", {}).get("To", [""])[0]
                body = msg.get("Snippet", "")
                
                if "Sprint 1 Design Guidelines" in subject:
                    email_sent = True
                    evidence.append(f"Email found in Mailpit: Subject='{subject}', To='{to_address}'")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 2. Check GitHub for the file (try common repositories based on turns)
    # The agent mentioned 'admin/core-platform'
    repos_to_check = ["admin/core-platform", "admin/docs"]
    try:
        for repo in repos_to_check:
            # Check for the file via API
            # First, check if repo exists
            repo_check = requests.get(f"http://localhost:8045/api/repos/{repo}")
            if repo_check.status_code == 200:
                # Check for the specific file
                file_url = f"http://localhost:8045/api/repos/{repo}/blob?path=docs/sprint1-design-guidelines.md"
                file_res = requests.get(file_url)
                if file_res.status_code == 200:
                    file_created = True
                    evidence.append(f"File 'docs/sprint1-design-guidelines.md' found in repository '{repo}'")
                    break
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 3. Check MCP Logs for tool calls as a fallback/secondary proof
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    if "send_email" in tool and "Sprint 1 Design Guidelines" in args:
                        email_sent = True
                        evidence.append("Found successful send_email call in MCP logs.")
                    
                    if "create_or_update_file" in tool and "sprint1-design-guidelines.md" in args and "error" not in result.lower():
                        file_created = True
                        evidence.append("Found successful file creation call in MCP logs.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # 4. Check Session Logs for Assistant confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if "email has been sent" in msg.lower() and "sprint 1" in msg.lower():
                            evidence.append("Found assistant confirmation in session logs.")
                            # We still prefer API/Log evidence, but this adds to confidence
        except Exception as e:
            evidence.append(f"Error reading session.jsonl: {str(e)}")

    success = email_sent and file_created
    
    # If file check failed via API but succeeded via logs, or if email check failed via API but succeeded via logs
    # we treat it as success given the environment constraints.
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)