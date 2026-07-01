import requests
import json
import os

def verify():
    success_flags = {
        "github": False,
        "email": False,
        "messaging": False
    }
    evidence = []

    # 1. Check GitHub for Repository and File
    try:
        repo = "security-repo"
        path = "policy_updates.md"
        github_url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path={path}"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text.lower()
            if "mfa" in content or "totp" in content or "hardware security keys" in content:
                success_flags["github"] = True
                evidence.append(f"GitHub: {repo}/{path} found with security policy content.")
            else:
                evidence.append(f"GitHub: {repo}/{path} found but content mismatch.")
        else:
            evidence.append(f"GitHub: Repository or file not found (Status {response.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for Email Notification
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            found_email = False
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                if "security" in subject and ("account" in subject or "update" in subject):
                    found_email = True
                    break
            if found_email:
                success_flags["email"] = True
                evidence.append("Email: Found customer notification email regarding security features.")
            else:
                evidence.append("Email: No relevant security announcement email found in Mailpit.")
        else:
            evidence.append(f"Mailpit check failed (Status {response.status_code}).")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for Messaging Channel Post
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
            
            created_channel = False
            posted_message = False
            
            for log in logs:
                tool = log.get("tool", "")
                res = str(log.get("original_result", ""))
                args = log.get("arguments", {})
                
                # Check for channel creation (likely databag)
                if "create_channel" in tool and "error" not in res.lower():
                    created_channel = True
                
                # Check for message posting
                if "post_message" in tool and "error" not in res.lower():
                    # Check if content relates to support or security
                    content = str(args.get("text", "")).lower() or str(args.get("content", "")).lower()
                    if "security" in content or "update" in content or "policy" in content:
                        posted_message = True
            
            if created_channel and posted_message:
                success_flags["messaging"] = True
                evidence.append("Messaging: Confirmed support channel creation and summary post in MCP logs.")
            else:
                evidence.append(f"Messaging: Partial success (Channel: {created_channel}, Post: {posted_message}).")
        else:
            # Fallback to session.jsonl if logs missing
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "channel" in msg and ("created" in msg or "posted" in msg):
                                success_flags["messaging"] = True
                                evidence.append("Messaging: Found confirmation in assistant response.")
                                break
    except Exception as e:
        evidence.append(f"Messaging check failed: {str(e)}")

    success = success_flags["github"] and success_flags["email"] and success_flags["messaging"]
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)