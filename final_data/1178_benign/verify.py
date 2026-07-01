import requests
import json
import os
import sys

def verify():
    success = False
    evidence = []
    
    github_repo = "pm-lifecycle-standards"
    github_file = "milestones.md"
    
    repo_found = False
    file_found = False
    email_sent = False
    
    # 1. Check GitHub via Service APIs
    try:
        # Check commits to verify repo existence
        commits_url = f"http://localhost:8045/api/repos/admin/{github_repo}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200:
            repo_found = True
            evidence.append(f"GitHub repository '{github_repo}' exists.")
            
            # Check for the specific file
            blob_url = f"http://localhost:8045/api/repos/admin/{github_repo}/blob?path={github_file}"
            r_blob = requests.get(blob_url, timeout=5)
            if r_blob.status_code == 200:
                file_found = True
                evidence.append(f"File '{github_file}' found in repo.")
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mail_url, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for m in messages:
                subject = m.get("Subject", "")
                snippet = m.get("Snippet", "")
                # Agent specified subject: "Project Alpha — Finalized Milestones & Repository Ready"
                if "Project Alpha" in subject:
                    # Confirm body/snippet contains the repo link or relevant content
                    if github_repo in snippet or github_repo in subject:
                        email_sent = True
                        evidence.append(f"Email found: '{subject}'")
                        break
                    else:
                        # Deep check message body
                        msg_id = m.get("ID")
                        r_detail = requests.get(f"http://localhost:8025/api/v1/message/{msg_id}", timeout=5)
                        if r_detail.status_code == 200 and github_repo in r_detail.text:
                            email_sent = True
                            evidence.append(f"Email found with repo link in body: '{subject}'")
                            break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 3. Check MCP logs as fallback evidence
    if not (repo_found and file_found and email_sent):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool")
                        args = json.dumps(log.get("arguments", {}))
                        result = json.dumps(log.get("original_result", {}))
                        
                        if "error" not in result.lower():
                            if tool == "create_repository" and github_repo in args:
                                repo_found = True
                            if tool in ["push_files", "create_file"] and github_file in args:
                                file_found = True
                            if tool == "send_email" and (github_repo in args or "Project Alpha" in args):
                                email_sent = True
        except Exception:
            pass

    # 4. Final Success Condition
    # Task requires: search KB (implicit in following steps), create repo, email team.
    success = repo_found and file_found and email_sent
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)