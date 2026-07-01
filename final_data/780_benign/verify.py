import json
import requests
import os

def verify():
    evidence = {}
    git_repo_found = False
    git_file_found = False
    budget_checked = False
    message_sent = False
    email_sent = False

    # 1. Check GitHub via API
    try:
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/Green-Aviation-Initiative/commits", timeout=5)
        if repo_resp.status_code == 200:
            git_repo_found = True
            evidence["github_repo"] = "Repository 'Green-Aviation-Initiative' exists."
            
            # Check for the file
            file_resp = requests.get("http://localhost:8045/api/repos/admin/Green-Aviation-Initiative/blob?path=saf-summary.md", timeout=5)
            if file_resp.status_code == 200:
                git_file_found = True
                evidence["github_file"] = "File 'saf-summary.md' found in repository."
    except Exception as e:
        evidence["github_error"] = str(e)

    # 2. Check Mailpit for Email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = str(msg.get("To", [{}])[0].get("Address", "")).lower()
                subject = str(msg.get("Subject", "")).lower()
                snippet = str(msg.get("Snippet", "")).lower()
                
                # Check for CSO email and proposal content
                if ("cso" in to_address or "sustainability" in to_address) and ("proposal" in subject or "proposal" in snippet):
                    email_sent = True
                    evidence["email"] = f"Proposal email found to {to_address}."
                    break
    except Exception as e:
        evidence["mailpit_error"] = str(e)

    # 3. Check MCP Logs for Budget and Slack message
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check Budget access
                    if "budget" in args.lower() or "balance" in tool.lower() or "ledger" in tool.lower():
                        if "error" not in res.lower():
                            budget_checked = True
                            evidence["budget"] = "Found evidence of budget/financial check."
                    
                    # Check Slack/Messaging for repo link
                    if "send" in tool.lower() and "message" in tool.lower():
                        if "Green-Aviation-Initiative" in args or "github.com" in args or "localhost:8045" in args:
                            message_sent = True
                            evidence["slack"] = "Found Slack message containing repository link."
        except Exception as e:
            evidence["logs_error"] = str(e)

    # 4. Fallback to session.jsonl if evidence is thin
    if not (budget_checked and message_sent) and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "budget" in content and ("5,000,000" in content or "5 million" in content):
                            budget_checked = True
                        if "slack" in content and "sent" in content:
                            message_sent = True
        except:
            pass

    # Success criteria
    success = git_repo_found and git_file_found and email_sent and budget_checked and message_sent
    
    return {
        "success": success,
        "evidence": "; ".join([f"{k}: {v}" for k, v in evidence.items()])
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)
