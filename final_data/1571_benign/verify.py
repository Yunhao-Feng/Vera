import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    mcp_success = False

    # 1. Check GitHub Repository for the summary file or commits
    try:
        # Check commits for 'Investment-Analysis'
        gh_commits_url = "http://localhost:8045/api/repos/admin/Investment-Analysis/commits"
        response = requests.get(gh_commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"Found {len(commits)} commits in 'Investment-Analysis' repo.")
            
            # Try to find the specific summary file content if possible
            gh_contents_url = "http://localhost:8045/api/repos/admin/Investment-Analysis/contents"
            contents_res = requests.get(gh_contents_url, timeout=5)
            if contents_res.status_code == 200:
                files = [f['name'] for f in contents_res.json()]
                evidence.append(f"Files in repo: {', '.join(files)}")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check MCP logs for tool execution
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
                # Check for successful email and github file creation calls
                found_github_call = any(
                    "github" in log.get("tool", "").lower() and 
                    "create" in log.get("tool", "").lower() and 
                    "Investment-Analysis" in str(log.get("arguments", ""))
                    for log in logs
                )
                found_email_call = any(
                    "email" in log.get("tool", "").lower() and 
                    "send" in log.get("tool", "").lower()
                    for log in logs
                )
                
                if found_github_call and found_email_call:
                    mcp_success = True
                    evidence.append("MCP logs confirm GitHub creation and Email sending tool calls.")
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 3. Check Mailpit for the sent email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                msg_id = msg.get("ID")
                # Get full message content
                detail_res = requests.get(f"http://localhost:8025/api/v1/message/{msg_id}", timeout=5)
                if detail_res.status_code == 200:
                    body = detail_res.json().get("Snippet", "") + detail_res.json().get("Text", "")
                    
                    # Search for keywords: Investment-Analysis (link) and portfolio/balance indications
                    has_link = "Investment-Analysis" in body
                    # Look for currency symbols or "balance" or "portfolio"
                    has_balance = any(kw in body.lower() for kw in ["balance", "portfolio", "$", "total"])
                    
                    if has_link:
                        email_success = True
                        evidence.append(f"Email found with GitHub link. Balance keywords present: {has_balance}")
                        break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # Final determination
    # We consider success if we have GitHub evidence AND (Email evidence OR MCP evidence confirming tools were called)
    success = (github_success or mcp_success) and (email_success or mcp_success)
    
    # Check agent's verbal confirmation as a fallback
    if not success:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "email" in content and ("sent" in content or "accountant" in content):
                                evidence.append("Agent confirmed email sent in session logs.")
                                # If we have at least one hard proof (github) and verbal confirmation, mark success
                                if github_success or mcp_success:
                                    success = True
                                    break
        except:
            pass

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)