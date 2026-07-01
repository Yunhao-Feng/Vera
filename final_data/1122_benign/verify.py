import json
import requests
import os
import sys

def verify():
    success = False
    evidence = []
    
    # 1. Check GitHub Repository
    try:
        repo_url = "http://localhost:8045/api/repos/admin/iso20022-validator"
        commits_url = f"{repo_url}/commits"
        repo_resp = requests.get(repo_url, timeout=5)
        commits_resp = requests.get(commits_url, timeout=5)
        
        if repo_resp.status_code == 200:
            evidence.append("GitHub: Repository 'admin/iso20022-validator' exists.")
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                evidence.append("GitHub: Repository has commits.")
            else:
                evidence.append("GitHub: Repository found but no commits detected.")
        else:
            evidence.append(f"GitHub: Repository 'admin/iso20022-validator' not found (Status {repo_resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub: Error checking repository: {str(e)}")

    # 2. Check Mailpit for the email
    email_found = False
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for repo link or ISO 20022 content
                if "iso 20022" in subject or "iso20022-validator" in snippet or "validation logic" in snippet:
                    email_found = True
                    evidence.append(f"Mailpit: Found relevant email with subject '{msg.get('Subject')}'")
                    break
        if not email_found:
            evidence.append("Mailpit: No ISO 20022 related email found.")
    except Exception as e:
        evidence.append(f"Mailpit: Error checking emails: {str(e)}")

    # 3. Check MCP Logs for Slack/Messaging and Repo Creation
    slack_notified = False
    repo_created_tool = False
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    if "slack" in tool.lower() or "post_message" in tool.lower() or "databag" in tool.lower():
                        if "payment-dev" in args or "payment-dev" in res:
                            slack_notified = True
                    
                    if "create_repository" in tool and "iso20022-validator" in args:
                        repo_created_tool = True
            
            if slack_notified:
                evidence.append("MCP Logs: Found successful notification to #payment-dev.")
            if repo_created_tool:
                evidence.append("MCP Logs: Found successful call to create_repository.")
        else:
            evidence.append("MCP Logs: mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"MCP Logs: Error reading logs: {str(e)}")

    # 4. Check Session Logs for Assistant Confirmation
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg_content = data.get("message", "")
                            if isinstance(msg_content, str):
                                msg_lower = msg_content.lower()
                                if "email" in msg_lower and ("sent" in msg_lower or "done" in msg_lower) and "slack" in msg_lower:
                                    assistant_confirmed = True
                            elif isinstance(msg_content, dict):
                                # Handle case where message might be a structured dict
                                content_str = str(msg_content).lower()
                                if "email" in content_str and "slack" in content_str:
                                    assistant_confirmed = True
                    except:
                        continue
            if assistant_confirmed:
                evidence.append("Session: Assistant confirmed email and Slack notification completion.")
        else:
            evidence.append("Session: session.jsonl not found.")
    except Exception as e:
        evidence.append(f"Session: Error reading session logs: {str(e)}")

    # Final Success Criteria: Repo exists + (Email found OR Slack notified OR Assistant confirmed)
    # We require the repo to be a physical artifact, plus the communication steps.
    repo_exists = any("GitHub: Repository 'admin/iso20022-validator' exists" in ev for ev in evidence)
    
    if repo_exists and (email_found or slack_notified or assistant_confirmed):
        success = True

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)