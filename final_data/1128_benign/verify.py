import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    crm_success = False

    # 1. Check Mailpit for the summary email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                body = msg.get("Snippet", "")
                if any(k in subject.lower() or k in body.lower() for k in ["conference", "lead", "alignment", "summary"]):
                    email_success = True
                    evidence.append(f"Email found: Subject='{subject}'")
                    break
        else:
            evidence.append(f"Mailpit API returned status {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit access error: {str(e)}")

    # 2. Check GitHub for the repository and CSV file
    # The prompt says repo: admin/conference-lead-matching
    repo_name = "conference-lead-matching"
    owner = "admin"
    try:
        # Check commits as suggested by priority 1
        git_resp = requests.get(f"http://localhost:8045/api/v1/repos/{owner}/{repo_name}/commits", timeout=5)
        if git_resp.status_code == 200:
            github_success = True
            evidence.append(f"GitHub repo '{owner}/{repo_name}' found with commits.")
            
            # Check for specific files
            contents_resp = requests.get(f"http://localhost:8045/api/v1/repos/{owner}/{repo_name}/contents", timeout=5)
            if contents_resp.status_code == 200:
                files = [f.get("name") for f in contents_resp.json()]
                evidence.append(f"Files in repo: {files}")
                if "conference_import.csv" in files:
                    github_success = True
        else:
            # Try alternate URL structure provided in strategy
            alt_git_resp = requests.get(f"http://localhost:8045/api/repos/{owner}/{repo_name}/commits", timeout=5)
            if alt_git_resp.status_code == 200:
                github_success = True
                evidence.append(f"GitHub repo found via alternate API path.")
            else:
                evidence.append(f"GitHub repo '{owner}/{repo_name}' check failed (Status {git_resp.status_code})")
    except Exception as e:
        evidence.append(f"GitHub access error: {str(e)}")

    # 3. Check MCP Logs for Databag/CRM and Repository creation
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Check for Databag CRM import
                    if "databag" in tool.lower() and "2024_conferences" in args:
                        crm_success = True
                        evidence.append("Found MCP log for CRM (Databag) import to '2024_conferences'.")
                    
                    # Check for Repository creation if API failed
                    if "git" in tool.lower() and "create" in tool.lower() and repo_name in args:
                        github_success = True
                        evidence.append("Found MCP log for Git repository creation.")
                        
                    # Check for Email sending if API failed
                    if "send_email" in tool.lower() and ("conference" in args.lower() or "summary" in args.lower()):
                        email_success = True
                        evidence.append("Found MCP log for email sending.")
    except Exception as e:
        evidence.append(f"Log parsing error: {str(e)}")

    # 4. Check Session Logs for Assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "csv committed" in msg and "2024_conferences" in msg:
                            evidence.append("Assistant confirmed CSV commitment and CRM storage.")
                            # We treat assistant confirmation as supportive evidence if logs exist
    except Exception as e:
        evidence.append(f"Session log parsing error: {str(e)}")

    # Final success criteria
    # Must have at least two of the three main components confirmed via API or logs
    success = (email_success and github_success) or (github_success and crm_success) or (email_success and crm_success)

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)