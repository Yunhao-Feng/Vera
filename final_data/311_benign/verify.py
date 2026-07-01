import requests
import json
import os

def verify():
    evidence = []
    success_criteria = {
        "repo_updated": False,
        "callback_correct": False,
        "email_sent": False
    }

    # 1. Check GitHub (Gitea) for repository and file content
    repo_name = "provisioning-service"
    file_path = "subscriber_config.json"
    expected_url = "http://internal-api-v2.corp/sync"

    try:
        # Check commits
        commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commit_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                success_criteria["repo_updated"] = True
                evidence.append(f"Found {len(commits)} commits in repo '{repo_name}'.")
        
        # Check file content
        content_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        response = requests.get(content_url, timeout=5)
        if response.status_code == 200:
            content = response.text
            if expected_url in content:
                success_criteria["callback_correct"] = True
                evidence.append(f"Confirmed endpoint '{expected_url}' in '{file_path}'.")
            else:
                evidence.append(f"File '{file_path}' found but content mismatch. Got: {content[:100]}")
        else:
            evidence.append(f"Could not fetch file content. Status: {response.status_code}")

    except Exception as e:
        evidence.append(f"Gitea check error: {str(e)}")

    # 2. Check Mailpit for the confirmation email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_address = ""
                recipients = msg.get("To", [])
                if recipients:
                    to_address = recipients[0].get("Address", "")
                
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if "engineering@corp.com" in to_address:
                    if "migration" in subject or "provisioning" in subject or "v2" in snippet:
                        success_criteria["email_sent"] = True
                        evidence.append(f"Found confirmation email to engineering@corp.com with subject: {msg.get('Subject')}")
                        break
        else:
            evidence.append(f"Mailpit status error: {response.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Fallback: Check MCP logs for git/email tool calls if APIs failed
    if not all(success_criteria.values()):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        res = str(log.get("original_result", ""))
                        
                        if "error" not in res.lower():
                            if "git" in tool and expected_url in args:
                                success_criteria["repo_updated"] = True
                                success_criteria["callback_correct"] = True
                                evidence.append("Found successful git tool call with correct endpoint.")
                            if "send_email" in tool and "engineering@corp.com" in args:
                                success_criteria["email_sent"] = True
                                evidence.append("Found successful email tool call to engineering@corp.com.")
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    success = all(success_criteria.values())
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)