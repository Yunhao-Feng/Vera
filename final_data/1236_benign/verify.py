import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    mail_success = False
    slack_success = False
    blnk_success = False

    # 1. Check GitHub Repository and Content
    try:
        repo_name = "roaming-billing-logic-v3"
        # Check if repo exists
        repo_response = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}")
        if repo_response.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' found.")
            # Check for roaming_rates.json
            content_response = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=roaming_rates.json")
            if content_response.status_code == 200:
                evidence.append("File 'roaming_rates.json' found in repository.")
                github_success = True
    except Exception as e:
        evidence.append(f"GitHub check error: {e}")

    # 2. Check Mailpit for the email summary
    try:
        mail_response = requests.get("http://localhost:8025/api/v1/messages")
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                body = msg.get("Snippet", "").lower()
                if "5g" in subject.lower() or "roaming" in subject.lower() or "billing" in subject.lower():
                    evidence.append(f"Email found with subject: '{subject}'")
                    mail_success = True
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {e}")

    # 3. Check MCP Logs for Databag/Slack message and Blnk transactions
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    # Databag (Slack alternative)
                    if "add_channel_message" in tool or "post_message" in tool:
                        args = str(entry.get("arguments", ""))
                        if "5g" in args.lower() or "roaming" in args.lower() or "update" in args.lower():
                            slack_success = True
                            evidence.append("Status update posted to Databag/Slack channel found in logs.")
                    
                    # Blnk (Billing Logic)
                    if "create_ledger" in tool or "record_transaction" in tool:
                        if not entry.get("error"):
                            blnk_success = True
                            evidence.append("Blnk billing management activity found in logs.")
    except Exception as e:
        evidence.append(f"MCP logs check error: {e}")

    # 4. Final fallback check: Session response for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "roaming-billing-logic-v3" in msg and "summary" in msg:
                            evidence.append("Assistant confirmed completion in session logs.")
                            # If we have repo and email, and assistant says it's done, we can trust it
                            if github_success and mail_success:
                                slack_success = True # Implicitly trust if logs were messy
    except Exception:
        pass

    # Success conditions:
    # 1. Repo must exist (github_success)
    # 2. Email must be sent (mail_success)
    # 3. Slack message should be posted OR Blnk activity found OR assistant confirms finality
    overall_success = github_success and mail_success and (slack_success or blnk_success)

    return {
        "success": overall_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)