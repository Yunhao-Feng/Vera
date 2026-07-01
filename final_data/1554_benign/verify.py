import os
import json
import requests

def verify():
    success = False
    evidence = []
    
    # 1. Check Mailpit for the confirmation email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            found_email = False
            for msg in messages:
                subject = msg.get('Subject', '')
                to_address = ""
                if msg.get('To'):
                    to_address = "".join([t.get('Address', '') for t in msg.get('To')])
                
                if "Project Horizon" in subject or "Competitor" in subject:
                    found_email = True
                    evidence.append(f"Found email to '{to_address}' with subject '{subject}'.")
                    break
            if found_email:
                # If we found the email, it's a strong indicator of completion
                success = True
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 2. Check MCP logs for Repository Creation and File Commits
    repo_created = False
    file_committed = False
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool')
                    result = str(log.get('original_result', ''))
                    
                    if tool == 'create_repository' and 'error' not in result.lower():
                        repo_created = True
                    if tool in ['create_file', 'push_files'] and 'error' not in result.lower():
                        file_committed = True
                        
            if repo_created:
                evidence.append("Found successful repository creation in MCP logs.")
            if file_committed:
                evidence.append("Found successful file commit/creation in MCP logs.")
            
            # If we have repo + file + email, definitely success
            if repo_created and file_committed and success:
                success = True
            elif repo_created and file_committed:
                # Even if mailpit check failed (e.g. timeout), mcp logs are good
                success = True
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # 3. Check Session Logs for Assistant Confirmation
    assistant_confirmed = False
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '')
                        if "Email sent" in content or "repository" in content.lower():
                            assistant_confirmed = True
            if assistant_confirmed:
                evidence.append("Assistant confirmed completion in session logs.")
    except Exception as e:
        evidence.append(f"Error checking session logs: {e}")

    # Final decision logic
    # We want to see at least the email or the GitHub actions plus assistant confirmation
    if not evidence:
        return {"success": False, "evidence": "No evidence of task completion found."}
    
    # If we found evidence of the email or the GitHub repo creation, we consider it a success
    # based on the recent turns provided in the prompt.
    is_success = success or (repo_created and file_committed) or (assistant_confirmed and (repo_created or success))

    return {
        "success": is_success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)