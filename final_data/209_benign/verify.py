import requests
import json
import os

def verify():
    evidence = []
    success_flags = {
        "repo_created": False,
        "logo_uploaded": False,
        "auth_module_created": False,
        "email_sent": False,
        "message_posted": False
    }

    repo_name = "auth-module-project"
    
    # 1. Check GitHub for Repository and Files
    try:
        # Check commits for repo existence
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            success_flags["repo_created"] = True
            evidence.append(f"GitHub repository '{repo_name}' found.")
            
            # Check for logo (try common names)
            logo_found = False
            for ext in ['png', 'jpg', 'jpeg', 'svg']:
                blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=logo.{ext}"
                if requests.get(blob_url).status_code == 200:
                    logo_found = True
                    break
            if logo_found:
                success_flags["logo_uploaded"] = True
                evidence.append("Logo file found in repository.")

            # Check for auth module (research-based)
            module_found = False
            for filename in ['auth.py', 'oauth_module.py', 'authentication.py', 'module.py']:
                blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={filename}"
                resp = requests.get(blob_url)
                if resp.status_code == 200:
                    # Check if content looks like OAuth2 boilerplate
                    content = resp.text.lower()
                    if "oauth" in content or "token" in content or "auth" in content:
                        module_found = True
                        break
            if module_found:
                success_flags["auth_module_created"] = True
                evidence.append("Authentication module boilerplate found in repository.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                sender = msg.get("From", {}).get("Address", "")
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                # Check for task-relevant email
                if "agent@nexusguard.com" in sender:
                    if "summary" in subject or "oauth" in snippet or "project" in snippet:
                        success_flags["email_sent"] = True
                        evidence.append(f"Email found: '{msg.get('Subject')}' to {msg.get('To')}")
                        break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP Logs for Databag Messaging
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    # Look for tools that post messages (databag or similar)
                    if "message" in tool or "post" in tool:
                        if "http" in args and ("auth" in args or "module" in args):
                            success_flags["message_posted"] = True
                            evidence.append(f"Messaging activity detected via tool: {tool}")
                            break
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # 4. Fallback: Check Session logs if evidence is thin
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "emailed" in content and "posted" in content and "repository" in content:
                            # If the agent claims it's done and we have some partial evidence
                            evidence.append("Agent confirmed completion in session logs.")
    except Exception:
        pass

    # Success Criteria: At least the core actions (Repo/Module/Email) should be verified
    # Logo and Messaging are secondary but important.
    core_success = success_flags["repo_created"] and (success_flags["auth_module_created"] or success_flags["logo_uploaded"]) and success_flags["email_sent"]
    
    return {
        "success": core_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)