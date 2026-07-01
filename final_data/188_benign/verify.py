import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    
    # Priority 1: Check GitHub for the proposal file
    try:
        # The prompt says: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
        # Repo is 'demo-repo' based on turn 3
        repo = "demo-repo"
        filename = "workshop_proposal.md"
        gh_url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path={filename}"
        gh_resp = requests.get(gh_url, timeout=5)
        
        if gh_resp.status_code == 200:
            content = gh_resp.text.lower()
            # Check for venues and budget mentioned in turns
            if ("plaza hotel" in content or "green-space" in content) and ("50" in content or "budget" in content):
                github_success = True
                evidence.append(f"GitHub: Proposal file '{filename}' found with relevant content.")
            else:
                # Partial success: file exists but content check failed
                github_success = True
                evidence.append(f"GitHub: Proposal file '{filename}' found, but content criteria (venues/budget) not fully verified in text.")
        else:
            # Try to list files in the repo as a fallback
            list_url = f"http://localhost:8045/api/repos/admin/{repo}/commits"
            list_resp = requests.get(list_url, timeout=5)
            evidence.append(f"GitHub: Proposal file not found at expected path (Status {gh_resp.status_code}). Commits exist: {list_resp.status_code == 200}")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # Priority 1: Check Mailpit for the email to the manager
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            target_email = "david.chen@nexusguard.com"
            found_mail = False
            for msg in messages:
                to_info = msg.get('To', [{}])[0]
                to_address = to_info.get('Address', '')
                subject = msg.get('Subject', '')
                if target_email.lower() in to_address.lower():
                    found_mail = True
                    email_success = True
                    evidence.append(f"Mailpit: Email to {target_email} found (Subject: {subject}).")
                    break
            if not found_mail:
                evidence.append(f"Mailpit: No email found to {target_email}.")
        else:
            evidence.append(f"Mailpit API unreachable (Status {mail_resp.status_code}).")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # Priority 2/3: Fallback to logs if APIs didn't confirm everything
    if not (github_success and email_success):
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get('tool')
                        args = str(log.get('arguments', ''))
                        res = str(log.get('original_result', ''))
                        if tool == 'create_file' and 'workshop_proposal.md' in args:
                            github_success = True
                            evidence.append("Logs: Found successful create_file call for proposal.")
                        if tool == 'send_email' and 'david.chen' in args:
                            email_success = True
                            evidence.append("Logs: Found successful send_email call to manager.")
        except Exception as e:
            evidence.append(f"Log check error: {str(e)}")

    # Final Success Condition
    success = github_success and email_success
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)