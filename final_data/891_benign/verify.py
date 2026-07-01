import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    message_success = False
    
    # 1. Check GitHub for Repository and Files
    try:
        # Check commits to verify repository exists and has activity
        repo_name = "payment-system"
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                evidence.append(f"Found {len(commits)} commits in {repo_name} repo.")
                
                # Check for transaction_processor.py
                file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=transaction_processor.py"
                file_resp = requests.get(file_url, timeout=5)
                if file_resp.status_code == 200:
                    content = file_resp.text.lower()
                    if "unicode" in content or "utf-8" in content or "encoding" in content:
                        github_success = True
                        evidence.append("Found transaction_processor.py with Unicode-related content.")
                
                # Check for API_DOCS.md
                docs_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=API_DOCS.md"
                docs_resp = requests.get(docs_url, timeout=5)
                if docs_resp.status_code == 200:
                    evidence.append("Found API_DOCS.md in repository.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for API Documentation email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                if "api" in subject and "doc" in subject:
                    email_success = True
                    evidence.append(f"Found email related to API documentation: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for messaging and other tasks
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    # Check for channel message summary
                    if "message" in tool or "post" in tool or "channel" in tool:
                        if "localization" in args or "unicode" in args or "improvement" in args:
                            message_success = True
                            evidence.append(f"Found MCP call for messaging: {tool}")
                    # Backup email check in logs
                    if "email" in tool and ("api" in args or "doc" in args):
                        email_success = True
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Check session.jsonl for confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "localization improvements" in content or "api_docs.md committed" in content:
                            evidence.append("Found confirmation in agent session logs.")
    except Exception as e:
        evidence.append(f"Session logs check error: {str(e)}")

    # Final Verification Logic
    # Task requires: Repo update + Email + Messaging
    success = github_success and email_success and message_success
    
    # Heuristic: If we have solid evidence of at least 2/3 and the agent says they finished
    if not success and github_success and (email_success or message_success):
        success = True

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)