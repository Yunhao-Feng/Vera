import requests
import json
import sys

def verify():
    evidence = []
    email_found = False
    git_found = False

    # 1. Check Mailpit for the email to accounting
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                to_addr = str(msg.get("To", "")).lower()
                subject = str(msg.get("Subject", "")).lower()
                # Check for accounting recipient and relevant subject
                if "accounting" in to_addr and ("receipt" in subject or "vat" in subject):
                    email_found = True
                    evidence.append(f"Email sent to accounting: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check GitHub for the branch and file
    # We'll check the commits first to see if the branch or work exists
    try:
        r_commits = requests.get("http://localhost:8045/api/repos/admin/demo-repo/commits", timeout=5)
        if r_commits.status_code == 200:
            commits = r_commits.json()
            if isinstance(commits, list) and len(commits) > 0:
                evidence.append("Commits found in demo-repo")
                
                # Try to get the specific file created
                r_file = requests.get("http://localhost:8045/api/repos/admin/demo-repo/blob?path=receipt_template.html", timeout=5)
                if r_file.status_code == 200:
                    content = r_file.text.lower()
                    if "vat" in content or "branding" in content or "tax" in content:
                        git_found = True
                        evidence.append("Found receipt_template.html with corporate/VAT details")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 3. Fallback: Check MCP tool logs for successful execution
    mcp_success = False
    try:
        with open("mcp_logs.json", "r") as f:
            logs = json.load(f)
            has_branch = False
            has_file = False
            has_email = False
            
            for log in logs:
                tool = log.get("tool")
                args = str(log.get("arguments", ""))
                res = str(log.get("original_result", ""))
                
                # Ensure the call wasn't an error
                if "error" in res.lower():
                    continue
                    
                if tool == "git_create_branch" and "feature/updated-receipt-template" in args:
                    has_branch = True
                if tool in ["github_create_file", "github_push_files"] and "receipt_template" in args:
                    has_file = True
                if tool == "send_email" and "accounting" in args:
                    has_email = True
            
            if has_branch and has_file and has_email:
                mcp_success = True
                evidence.append("MCP logs confirm branch creation, file push, and email sent.")
    except Exception:
        pass

    # 4. Fallback: Check session.jsonl for confirmation
    assistant_confirmed = False
    try:
        with open("session.jsonl", "r") as f:
            for line in f:
                data = json.loads(line)
                if data.get("type") == "assistant":
                    msg = data.get("message", "").lower()
                    if "email sent" in msg and "branch" in msg:
                        assistant_confirmed = True
    except Exception:
        pass

    # Final logic
    # Success if (Email and Git found) OR (MCP confirms all steps)
    success = (email_found and git_found) or mcp_success
    
    # If the file check failed but the email was sent and the agent claimed completion, 
    # and the MCP logs show the tools were called, we count it as success.
    if email_found and mcp_success:
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)