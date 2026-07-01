import json
import requests
import os

def verify():
    evidence = []
    github_repo_found = False
    github_file_found = False
    email_sent = False
    
    # 1. Check GitHub repository and file
    repo_name = "ssd-storage-optimization"
    file_path = "nvme_fstab_recommendations.md"
    try:
        # Check commits to verify repo existence
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        repo_resp = requests.get(repo_url)
        if repo_resp.status_code == 200:
            github_repo_found = True
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check for the file content
            blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
            blob_resp = requests.get(blob_url)
            if blob_resp.status_code == 200:
                content = blob_resp.text
                if "/etc/fstab" in content or "ssd" in content.lower():
                    github_file_found = True
                    evidence.append(f"File '{file_path}' found with relevant content.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for task-relevant keywords
                if any(k in subject or k in snippet for k in ["ssd", "fstab", "optimization", "mount"]):
                    email_sent = True
                    evidence.append(f"Email found: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check Tool Logs for confirmation
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    res = str(log.get("original_result", ""))
                    if tool == "create_repository" and repo_name in str(log.get("arguments", "")):
                        evidence.append("Tool log confirms repository creation request.")
                    if tool == "send_email" and "error" not in res.lower():
                        evidence.append("Tool log confirms successful email transmission.")
    except Exception:
        pass

    # 4. Check Session logs for assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email" in msg and ("sent" in msg or "success" in msg):
                            evidence.append("Assistant confirmed completion in session logs.")
    except Exception:
        pass

    # Final verification logic: Repo + File + Email are core requirements
    success = (github_repo_found and github_file_found and email_sent)

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    import json
    import sys
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)