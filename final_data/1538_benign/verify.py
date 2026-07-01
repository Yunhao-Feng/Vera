import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_success = False
    email_success = False
    ledger_success = False

    # 1. Check GitHub for the repository
    try:
        # Based on turns, repo might be named "Renewable-Portfolio"
        repos_response = requests.get("http://localhost:8045/api/repos/admin")
        if repos_response.status_code == 200:
            repos = repos_response.json()
            # Check if any repo name contains "renewable" or "portfolio"
            for repo in repos:
                if "renewable" in repo['name'].lower() or "portfolio" in repo['name'].lower():
                    github_success = True
                    evidence.append(f"GitHub repository found: {repo['name']}")
                    break
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the final email
    try:
        mail_response = requests.get("http://localhost:8025/api/v1/messages")
        if mail_response.status_code == 200:
            messages = mail_response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Search for task keywords in subject or snippet
                if "renewable" in subject or "portfolio" in subject or "renewable" in snippet:
                    email_success = True
                    evidence.append(f"Email sent with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP logs for ledger creation and email tool calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool")
                    res = str(entry.get("original_result", ""))
                    args = str(entry.get("arguments", ""))
                    
                    if tool == "create_ledger" and "Renewable-Portfolio" in args:
                        ledger_success = True
                        evidence.append("Blnk ledger creation tool call found for 'Renewable-Portfolio'.")
                    
                    if tool == "send_email" and ("renewable" in args.lower() or "portfolio" in args.lower()):
                        email_success = True # Backup check
                        evidence.append("Email tool call found in MCP logs.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # 4. Final Verification Logic
    # Task requires research (agent text), repo (GitHub), price alerts/ledger (Blnk), and email.
    if email_success and (github_success or ledger_success):
        return {
            "success": True,
            "evidence": "; ".join(evidence)
        }
    else:
        return {
            "success": False,
            "evidence": "Missing components. Evidence found: " + "; ".join(evidence)
        }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)