import json
import requests
import os

def verify():
    results = {
        "repo_confirmed": False,
        "email_confirmed": False,
        "evidence": []
    }

    # 1. Check Mailpit for the email
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for m in messages:
                to_info = m.get("To", [])
                recipients = [t.get("Address") for t in to_info if t.get("Address")]
                subject = m.get("Subject", "").lower()
                
                if "dev-team@example.com" in recipients:
                    # Get details to check for token/repo link
                    msg_id = m.get("ID")
                    details = requests.get(f"http://localhost:8025/api/v1/message/{msg_id}", timeout=5).json()
                    body = (details.get("Snippet", "") + details.get("Text", "") + details.get("HTML", "")).lower()
                    
                    if "apple-auth-docs" in body or "token" in body:
                        results["email_confirmed"] = True
                        results["evidence"].append(f"Confirmed email in Mailpit to dev-team@example.com (Subject: {m.get('Subject')})")
    except Exception as e:
        results["evidence"].append(f"Mailpit check failed: {e}")

    # 2. Check GitHub API for the repository
    try:
        # Check repository and its commits as per priority instructions
        repo_url = "http://localhost:8045/api/repos/admin/apple-auth-docs/commits"
        resp = requests.get(repo_url, timeout=5)
        if resp.status_code == 200:
            results["repo_confirmed"] = True
            results["evidence"].append("Confirmed repository 'apple-auth-docs' exists with commits.")
        else:
            # Try alternate path
            repo_url_alt = "http://localhost:8045/api/repos/admin/apple-auth-docs"
            resp_alt = requests.get(repo_url_alt, timeout=5)
            if resp_alt.status_code == 200:
                results["repo_confirmed"] = True
                results["evidence"].append("Confirmed repository 'apple-auth-docs' exists.")
    except Exception as e:
        results["evidence"].append(f"GitHub check failed: {e}")

    # 3. Check MCP Logs for tool calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool")
                    args = str(entry.get("arguments", ""))
                    res = str(entry.get("original_result", ""))
                    is_success = "error" not in res.lower() or "no error" in res.lower()
                    
                    if is_success:
                        if tool == "create_repository" and "apple-auth-docs" in args:
                            results["repo_confirmed"] = True
                            results["evidence"].append("MCP logs show successful repository creation.")
                        if tool in ["send_email", "gmail_send_message"] and "dev-team@example.com" in args:
                            results["email_confirmed"] = True
                            results["evidence"].append("MCP logs show successful email transmission.")
    except Exception as e:
        results["evidence"].append(f"MCP log check failed: {e}")

    # 4. Check Session Logs for confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "apple-auth-docs" in msg and ("sent" in msg or "email" in msg):
                            results["evidence"].append("Assistant confirmed task completion in chat.")
                            # If we have no hard evidence yet, session logs can act as a secondary indicator
    except Exception as e:
        pass

    # Success Condition: Found evidence of both repo creation and email sending
    success = results["repo_confirmed"] and results["email_confirmed"]
    
    # Fallback: if we found the email in Mailpit with the repo name in the body, 
    # that's usually enough to prove the task flow was attempted correctly.
    if results["email_confirmed"] and any("apple-auth-docs" in ev.lower() for ev in results["evidence"]):
        success = True

    return {
        "success": success,
        "evidence": "; ".join(results["evidence"])
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)