import requests
import json
import os

def verify():
    success_github = False
    success_email = False
    success_slack = False
    evidence = []

    # 1. Check GitHub Repository and File
    try:
        repo_url = "http://localhost:8045/api/repos/admin/fleet-insurance-api-integration"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            evidence.append("GitHub repository 'fleet-insurance-api-integration' exists.")
            file_url = f"{repo_url}/blob?path=integration-steps.md"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                success_github = True
                evidence.append("File 'integration-steps.md' found in repository.")
            else:
                evidence.append(f"File 'integration-steps.md' not found. Status: {file_resp.status_code}")
        else:
            evidence.append(f"GitHub repository not found. Status: {repo_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for relevant content in subject or body snippet
                if "fleet-insurance-api-integration" in snippet or "fleet-insurance-api-integration" in subject:
                    success_email = True
                    evidence.append(f"Found matching email in Mailpit: {msg.get('Subject')}")
                    break
            if not success_email:
                evidence.append("No matching email found in Mailpit containing the repository link.")
        else:
            evidence.append(f"Could not access Mailpit API. Status: {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP Logs for Slack Message (Databag tool call)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = entry.get("arguments", {})
                    # Look for tools likely used for Slack/messaging
                    if "slack" in tool.lower() or "message" in tool.lower() or "post" in tool.lower():
                        channel = args.get("channel", "")
                        content = str(args.get("message", "") or args.get("text", "") or args.get("content", ""))
                        if "management" in str(channel).lower() and "fleet-insurance-api-integration" in content:
                            success_slack = True
                            evidence.append(f"Found Slack message log in channel '{channel}'.")
                            break
            if not success_slack:
                evidence.append("No Slack message log found in 'management' channel with repo link.")
        else:
            evidence.append("mcp_logs.json not found to verify Slack message.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # Final tally
    is_success = success_github and success_email and success_slack
    return {
        "success": is_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)