import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    message_success = False
    sql_success = False

    # 1. Check GitHub for commits and files in admin/infra-optimizer
    try:
        repo = "admin/infra-optimizer"
        commits_url = f"http://localhost:8045/api/repos/{repo}/commits"
        response = requests.get(commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub: Found {len(commits)} commits in {repo}.")
                
                # Check for specific files
                files_to_check = ["queries/optimized_metrics.sql", "optimization_strategy.md"]
                found_files = []
                for file_path in files_to_check:
                    blob_url = f"http://localhost:8045/api/repos/{repo}/blob?path={file_path}"
                    blob_resp = requests.get(blob_url, timeout=5)
                    if blob_resp.status_code == 200:
                        found_files.append(file_path)
                if found_files:
                    sql_success = True
                    evidence.append(f"GitHub: Found files: {', '.join(found_files)}.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the performance report
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Snippet", "").lower() + msg.get("Subject", "").lower()
                if "performance report" in subject or "optimization" in subject:
                    email_success = True
                    evidence.append("Mailpit: Found email regarding performance report.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for messaging and other actions
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Check for messaging the lead
                    if "engineering-leads" in args and ("message" in tool or "post" in tool):
                        if "error" not in result.lower():
                            message_success = True
                            evidence.append("MCP Logs: Confirmed message sent to engineering-leads.")
                    
                    # Backup check for Git/SQL if API failed
                    if not github_success and "infra-optimizer" in args and "commit" in tool:
                        github_success = True
                        evidence.append("MCP Logs: Found git commit tool call for infra-optimizer.")
    except Exception as e:
        evidence.append(f"MCP Logs check failed: {str(e)}")

    # 4. Check Session Logs for Assistant Confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "message posted to the 'engineering-leads' channel" in content:
                            message_success = True
                        if "email sent" in content and "performance report" in content:
                            email_success = True
    except Exception as e:
        evidence.append(f"Session logs check failed: {str(e)}")

    # Final tally
    success = (github_success or sql_success) and email_success and message_success
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)