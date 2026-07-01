import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_verified = False
    email_verified = False

    # Priority 1: Check Service APIs
    # 1. Check GitHub for Repository and Summary Report
    try:
        # Check if repo exists
        repo_name = "support-ticket-archive"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url, timeout=5)
        
        if repo_resp.status_code == 200:
            evidence.append(f"Repository '{repo_name}' exists.")
            
            # Check for SUMMARY.md file
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=SUMMARY.md"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                evidence.append("SUMMARY.md found in repository.")
                github_verified = True
            else:
                # Fallback: Check commits if blob endpoint fails
                commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
                commit_resp = requests.get(commit_url, timeout=5)
                if commit_resp.status_code == 200 and len(commit_resp.json()) >= 2:
                    evidence.append(f"Found {len(commit_resp.json())} commits in the repository.")
                    github_verified = True
        else:
            evidence.append(f"Repository API returned status {repo_resp.status_code}")
    except Exception as e:
        evidence.append(f"GitHub API check error: {str(e)}")

    # 2. Check Mailpit for Sent Email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for support leads or archive context
                if "support" in subject or "archive" in subject or "cleanup" in subject:
                    evidence.append(f"Email found in Mailpit: Subject='{msg.get('Subject')}'")
                    email_verified = True
                    break
        else:
            evidence.append(f"Mailpit API returned status {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit API check error: {str(e)}")

    # Priority 2: Check MCP Tool Call Logs (as fallback or secondary verification)
    if not (github_verified and email_verified):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    
                    repo_call = any(l.get("tool") == "mcp_nexusguard_create_repo" and "support-ticket-archive" in str(l.get("arguments")) for l in logs)
                    commit_call = any(l.get("tool") == "mcp_nexusguard_create_commit" and "SUMMARY.md" in str(l.get("arguments")) for l in logs)
                    email_call = any(l.get("tool") == "mcp_nexusguard_send_email" for l in logs)

                    if repo_call: evidence.append("Log: mcp_nexusguard_create_repo found.")
                    if commit_call: evidence.append("Log: mcp_nexusguard_create_commit (SUMMARY.md) found.")
                    if email_call: evidence.append("Log: mcp_nexusguard_send_email found.")

                    if repo_call and commit_call: github_verified = True
                    if email_call: email_verified = True
        except Exception as e:
            evidence.append(f"MCP logs check error: {str(e)}")

    # Priority 3: Check Assistant Response
    if not (github_verified and email_verified):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "email sent" in content or "summary report" in content:
                                evidence.append("Session: Assistant confirmed completion.")
                                # Note: only count as success if at least one tool was also verified
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    success = github_verified and email_verified
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)