import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    slack_success = False

    # 1. Check GitHub for the configuration guidelines file
    try:
        repo = "payment-gateway-integration"
        file_path = "docs/configuration_guidelines.md"
        # Using the specified API format from prompt
        url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path={file_path}"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            content = response.text.lower()
            if "rate limit" in content or "blnk" in content:
                github_success = True
                evidence.append(f"GitHub: Found {file_path} in {repo} with rate limit info.")
            else:
                evidence.append(f"GitHub: File {file_path} exists but content might be missing details.")
        else:
            evidence.append(f"GitHub: Could not find file {file_path} (Status: {response.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email to finance
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                to_address = str(msg.get("To", "")).lower()
                # Check for finance recipient and relevant subject
                if "finance" in to_address and "rate limit" in subject:
                    email_success = True
                    evidence.append(f"Email: Found email to finance with subject '{msg.get('Subject')}'.")
                    break
            if not email_success:
                evidence.append("Email: No relevant email found in Mailpit.")
        else:
            evidence.append(f"Mailpit check failed: Status {response.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for Databag (Slack) message
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    # Check for tool call related to messaging and 'development' channel
                    if "post" in tool.lower() and "development" in args and "http" in args:
                        slack_success = True
                        evidence.append("Slack: Found tool call posting doc link to #development.")
                        break
            if not slack_success:
                evidence.append("Slack: No matching message found in MCP logs.")
        else:
            # Fallback to session.jsonl for assistant mention
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "development" in msg and ("posted" in msg or "sent" in msg):
                                slack_success = True
                                evidence.append("Slack: Assistant confirmed posting to #development.")
                                break
    except Exception as e:
        evidence.append(f"Slack check error: {str(e)}")

    # Final decision
    success = github_success and email_success and slack_success
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)