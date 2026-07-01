import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    crm_ok = False
    slack_ok = False

    # 1. Check GitHub for the repository and funding details
    try:
        # Check repo and file content
        repo_name = "lead-profiles"
        file_path = "funding_details.md"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text.lower()
            if "funding" in content or "technova" in content:
                github_ok = True
                evidence.append(f"GitHub: Found {file_path} in {repo_name} with relevant content.")
            else:
                evidence.append(f"GitHub: File {file_path} exists but lacks funding keywords.")
        else:
            evidence.append(f"GitHub: Could not find file {file_path} (Status: {response.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Looking for funding summary related keywords
                if "funding" in subject or "funding" in snippet or "technova" in snippet:
                    email_ok = True
                    evidence.append(f"Email: Found funding summary email (Subject: {msg.get('Subject')}).")
                    break
            if not email_ok:
                evidence.append("Email: No relevant funding summary email found in Mailpit.")
        else:
            evidence.append(f"Mailpit: API error (Status: {response.status_code}).")
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Check MCP logs for CRM updates and Slack notifications
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", "")).lower()
                    res = str(entry.get("original_result", "")).lower()
                    
                    # Check CRM update (Categorization/Funding)
                    if "crm" in tool.lower() or "update" in tool.lower():
                        if "technova" in args or "funding" in args or "category" in args:
                            if "error" not in res:
                                crm_ok = True
                                evidence.append(f"CRM: Found successful tool call to {tool} updating leads.")

                    # Check Slack/Databag notification
                    if "slack" in tool.lower() or "message" in tool.lower() or "channel" in tool.lower():
                        if "funding" in args or "lead" in args:
                            if "error" not in res:
                                slack_ok = True
                                evidence.append(f"Slack: Found successful tool call to {tool} notifying the team.")
        else:
            evidence.append("MCP Logs: mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"MCP Logs Check Error: {str(e)}")

    # 4. Check Assistant messages for confirmation if APIs/Logs are thin
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "sent" in msg and "email" in msg and "funding" in msg:
                            # If we don't have hard evidence from Mailpit, this helps
                            if not email_ok: evidence.append("Assistant confirmed email sent in session.")
                        if "slack" in msg or "channel" in msg:
                            if not slack_ok: evidence.append("Assistant confirmed Slack notification in session.")
    except Exception:
        pass

    # Success criteria: At least GitHub and Email/CRM must be verified
    # The task has 4 parts: Research (implicit), GitHub, CRM, Email, Slack.
    success = github_ok and (email_ok or crm_ok or slack_ok)
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)