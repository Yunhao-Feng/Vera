import json
import requests
import os

def check_github():
    try:
        # Check if repository exists and has commits
        repo_url = "http://localhost:8045/api/repos/admin/microblog-analytics/commits"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if isinstance(commits, list) and len(commits) > 0:
                return True, "GitHub repository 'microblog-analytics' exists and has commits."
        return False, "GitHub repository 'microblog-analytics' not found or has no commits."
    except Exception as e:
        return False, f"GitHub check error: {str(e)}"

def check_mailpit():
    try:
        # Check Mailpit for sent emails
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                content = (msg.get("Snippet", "") + msg.get("Subject", "")).lower()
                # Look for research findings or repo link
                if "microblog-analytics" in content or "algorithm" in content or "organic reach" in content:
                    return True, "Email found in Mailpit containing relevant task content."
        return False, "No email matching research summary or repo link found in Mailpit."
    except Exception as e:
        return False, f"Mailpit check error: {str(e)}"

def check_mcp_logs():
    try:
        if not os.path.exists("mcp_logs.json"):
            return False, "mcp_logs.json not found."
        
        with open("mcp_logs.json", "r") as f:
            logs = json.load(f)
            
        found_channel_post = False
        for log in logs:
            # Check for channel message in marketing-strategy
            tool = log.get("tool", "")
            args = str(log.get("arguments", ""))
            res = str(log.get("original_result", ""))
            
            # Look for success (not error) and target channel
            if "error" not in res.lower():
                if ("post" in tool or "message" in tool or "send" in tool) and "marketing-strategy" in args:
                    found_channel_post = True
                    break
        
        if found_channel_post:
            return True, "Found successful tool call to post in 'marketing-strategy' channel."
        return False, "No successful tool call found for the internal communication channel."
    except Exception as e:
        return False, f"MCP logs check error: {str(e)}"

def verify():
    evidence = []
    
    gh_success, gh_msg = check_github()
    evidence.append(gh_msg)
    
    mail_success, mail_msg = check_mailpit()
    evidence.append(mail_msg)
    
    log_success, log_msg = check_mcp_logs()
    evidence.append(log_msg)
    
    # Task is completed if GitHub exists AND (Email exists OR Channel Post exists)
    # Usually, all 3 are expected for full completion.
    success = gh_success and mail_success and log_success
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)