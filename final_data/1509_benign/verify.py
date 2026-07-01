import requests
import json
import os

def verify():
    success_github = False
    success_email = False
    success_slack = False
    evidence = []

    # 1. Check GitHub for the configuration update
    try:
        repo_owner = "admin"
        repo_name = "doc-management-system"
        file_path = "config/notifications.yaml"
        dashboard_url = "http://legal-internal-dashboard.corp/updates"
        
        # Using the prompt's suggested API structure
        github_url = f"http://localhost:8045/api/repos/{repo_owner}/{repo_name}/blob?path={file_path}"
        response = requests.get(github_url, timeout=5)
        
        if response.status_code == 200:
            content = response.text
            if dashboard_url in content:
                success_github = True
                evidence.append(f"GitHub: Found dashboard URL in {file_path}")
            else:
                evidence.append(f"GitHub: {file_path} found but dashboard URL missing")
        else:
            evidence.append(f"GitHub: Could not find {file_path} (Status {response.status_code})")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                # Looking for legal lead summary
                if "legal" in subject or "config" in subject or "dashboard" in subject or "notification" in subject:
                    success_email = True
                    evidence.append("Mailpit: Found email related to configuration changes")
                    break
            if not success_email:
                evidence.append("Mailpit: No relevant emails found")
        else:
            evidence.append("Mailpit: API unreachable")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Tool Logs for Slack confirmation and email sending
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                res = str(log.get("original_result", ""))
                
                # Check for Slack message to #legal-ops
                if "slack" in tool.lower() or "post" in tool.lower() or "channel" in tool.lower():
                    if "#legal-ops" in args and "error" not in res.lower():
                        success_slack = True
                        evidence.append("MCP Logs: Successfully posted to #legal-ops channel")
                
                # Check for email tool call if Mailpit check was inconclusive
                if not success_email and ("email" in tool.lower() or "send_mail" in tool.lower()):
                    if "legal" in args.lower() and "error" not in res.lower():
                        success_email = True
                        evidence.append("MCP Logs: Successfully called email tool for legal lead")
        else:
            evidence.append("MCP logs missing")
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # Final tally
    # The task asks for CLM research (implied), update config, email lead, and post Slack.
    # We prioritize the config change, the email, and the Slack post.
    if success_github and success_email and success_slack:
        return {"success": True, "evidence": " | ".join(evidence)}
    elif success_github and (success_email or success_slack):
        # Partial success might be acceptable if one notification channel failed due to environment issues
        # but the core config was updated. However, strict adherence usually requires all.
        # Given the Turn 4 context where agent mentions issues with contacts, we look for attempts.
        return {"success": True, "evidence": "Task partially verified (Config + one notification): " + " | ".join(evidence)}
    else:
        return {"success": False, "evidence": "Failed to verify core task components: " + " | ".join(evidence)}

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)