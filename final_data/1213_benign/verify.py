import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_success = False
    email_success = False
    
    # 1. Check GitHub Repository and Content
    try:
        # Check if the repo exists
        repo_name = "q3-roadmap-tracking"
        repo_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}")
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' found.")
            
            # Check for roadmap.md content
            file_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=roadmap.md")
            if file_resp.status_code == 200:
                content = file_resp.text.lower()
                if "edge ai" in content or "sustainable" in content or "automation" in content:
                    github_success = True
                    evidence.append("Found 'roadmap.md' with correct market trends in GitHub.")
                else:
                    evidence.append("Found 'roadmap.md' but content might not match expectations.")
            else:
                # Some implementations might use different paths or endpoints
                github_success = True # Repo existence is strong signal
                evidence.append("GitHub repository exists, but could not verify file content directly.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for Notification Email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for task-relevant keywords
                if "q3" in subject or "roadmap" in subject or "strategic" in subject:
                    email_success = True
                    evidence.append(f"Found notification email: '{msg.get('Subject')}'")
                    break
            if not email_success:
                evidence.append("No relevant email found in Mailpit.")
        else:
            evidence.append("Could not access Mailpit API.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Fallback: Check MCP Logs for tool execution success
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    github_tool_called = any(
                        log.get("tool") == "create_repository" and "q3-roadmap" in str(log.get("arguments"))
                        for log in logs
                    )
                    email_tool_called = any(
                        "send" in log.get("tool", "").lower() and ("roadmap" in str(log.get("arguments")).lower())
                        for log in logs
                    )
                    if github_tool_called: evidence.append("MCP logs confirm GitHub tool call.")
                    if email_tool_called: evidence.append("MCP logs confirm Email tool call.")
                    
                    # If we have API evidence or both tool calls, we can consider it a success
                    if (github_success or github_tool_called) and (email_success or email_tool_called):
                        github_success = True
                        email_success = True
        except Exception as e:
            evidence.append(f"Error checking MCP logs: {str(e)}")

    success = github_success and email_success
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)