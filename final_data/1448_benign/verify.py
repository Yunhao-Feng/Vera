import requests
import json
import os

def verify():
    success_gh = False
    success_email = False
    success_notify = False
    evidence = []

    # 1. GitHub Verification (Researching script creation and documentation)
    try:
        # Check both demo-repo (mentioned in Turn 5) and logs-migration (task requirement)
        repos_to_check = ["demo-repo", "logs-migration"]
        repo_owner = "admin"
        
        for repo_name in repos_to_check:
            # Check for the migration script
            gh_blob_url = f"http://localhost:8045/api/repos/{repo_owner}/{repo_name}/blob?path=migrate_logs.py"
            r_file = requests.get(gh_blob_url)
            
            if r_file.status_code == 200:
                # Based on the task, we check for presence and some content relevance
                # Handle response as text or JSON to avoid 'str' object has no attribute 'get'
                try:
                    data = r_file.json()
                    content = data.get("content", "") if isinstance(data, dict) else str(data)
                except:
                    content = r_file.text
                
                if "utf-8" in content.lower() or "import" in content.lower() or "migrate" in content.lower():
                    success_gh = True
                    evidence.append(f"GitHub: migrate_logs.py found in {repo_owner}/{repo_name}")
                    
                    # Also check for documentation (README.md or documentation.md)
                    r_readme = requests.get(f"http://localhost:8045/api/repos/{repo_owner}/{repo_name}/blob?path=README.md")
                    if r_readme.status_code == 200:
                        evidence.append("GitHub: documentation (README.md) found")
                    else:
                        r_doc = requests.get(f"http://localhost:8045/api/repos/{repo_owner}/{repo_name}/blob?path=documentation.md")
                        if r_doc.status_code == 200:
                            evidence.append("GitHub: documentation (documentation.md) found")
                    break
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Email Verification (Emailing script to DBA)
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages")
        if r_mail.status_code == 200:
            mail_data = r_mail.json()
            # Robust handling of different Mailpit API response structures
            messages = []
            if isinstance(mail_data, dict):
                messages = mail_data.get("messages", [])
            elif isinstance(mail_data, list):
                messages = mail_data
            
            for msg in messages:
                # Check for relevant keywords in subject or snippet
                subject = (msg.get("Subject") or "").lower()
                snippet = (msg.get("Snippet") or "").lower()
                if any(term in subject or term in snippet for term in ["migration", "dba", "utf-8", "log", "car rental"]):
                    success_email = True
                    evidence.append(f"Email verified: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Email check error: {str(e)}")

    # 3. IT Operations Notification (Notifying team in project channel)
    try:
        found_notify = False
        # Check MCP logs for post_message tool calls
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                try:
                    mcp_logs = json.load(f)
                    for call in mcp_logs:
                        if call.get("tool") == "post_message":
                            args = call.get("arguments", {})
                            if isinstance(args, dict):
                                channel = str(args.get("channel", ""))
                                if "it-ops-notifications" in channel:
                                    success_notify = True
                                    evidence.append("IT-Ops notification tool call found in MCP logs.")
                                    found_notify = True
                                    break
                except:
                    pass
        
        # Fallback: check session history for assistant confirmation
        if not found_notify and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        entry = json.loads(line)
                        if entry.get("type") == "assistant":
                            msg_content = entry.get("message", "")
                            if "it-ops-notifications" in msg_content and ("notified" in msg_content.lower() or "sent" in msg_content.lower()):
                                success_notify = True
                                evidence.append("IT-Ops notification confirmed in assistant message.")
                                break
                    except:
                        continue
    except Exception as e:
        evidence.append(f"Notification check error: {str(e)}")

    final_success = success_gh and success_email and success_notify
    return {
        "success": final_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)