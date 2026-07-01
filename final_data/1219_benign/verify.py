import requests
import json
import os

def verify():
    success_flags = {
        "email_sent": False,
        "github_repo_created": False,
        "github_file_created": False
    }
    evidence = []

    # 1. Check Mailpit for the final email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                # Check for the engineering lead recipient and relevant subject/snippet
                to_address = ""
                if msg.get("To"):
                    to_address = "".join([t.get("Address", "") for t in msg["To"]])
                
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if "engineering.lead" in to_address and ("architecture" in subject or "architecture" in snippet or "storage" in subject):
                    success_flags["email_sent"] = True
                    evidence.append(f"Found email sent to {to_address} with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 2. Check GitHub for the repository and architecture map
    # We'll check the specific repository and file mentioned in the turns
    repo_name = "storage-standardization-docs"
    file_path = "architecture_map.md"
    try:
        # Check if the blob exists (as per priority 1 strategy provided in task)
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        github_resp = requests.get(github_url, timeout=5)
        if github_resp.status_code == 200:
            success_flags["github_repo_created"] = True
            success_flags["github_file_created"] = True
            evidence.append(f"Found GitHub file at {repo_name}/{file_path}")
        else:
            # Fallback: check MCP logs for GitHub actions
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        if tool == "create_repository" and repo_name in args:
                            success_flags["github_repo_created"] = True
                        if tool == "create_file" and file_path in args and "error" not in res.lower():
                            success_flags["github_file_created"] = True
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 3. Check session logs for confirmation if APIs are ambiguous
    if not all(success_flags.values()):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "successfully sent" in content and "email" in content:
                                success_flags["email_sent"] = True
                            if "architecture_map.md" in content and "committed" in content:
                                success_flags["github_file_created"] = True
        except Exception as e:
            evidence.append(f"Error reading session.jsonl: {str(e)}")

    # Final tally
    is_success = success_flags["email_sent"] and success_flags["github_file_created"]
    
    return {
        "success": is_success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found in services or logs."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)