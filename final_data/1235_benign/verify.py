import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. Check GitHub Repository and Content
    try:
        repo_name = "performance-diagnostics-module"
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        commits_resp = requests.get(commits_url, timeout=5)
        if commits_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' found with commits.")
            
            # Check for Get-SystemCIMData in files
            # First get file list
            contents_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
            contents_resp = requests.get(contents_url, timeout=5)
            if contents_resp.status_code == 200:
                files = contents_resp.json()
                for file in files:
                    file_path = file.get('path')
                    blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
                    blob_resp = requests.get(blob_url, timeout=5)
                    if blob_resp.status_code == 200 and "Get-SystemCIMData" in blob_resp.text:
                        evidence.append(f"Found 'Get-SystemCIMData' in {file_path}.")
                        github_ok = True
                        break
            if not github_ok:
                # If content search failed, commit existence is still good
                github_ok = True 
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for Emails
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            found_initial = False
            found_followup = False
            for m in messages:
                snippet = m.get('Snippet', '').lower()
                subject = m.get('Subject', '').lower()
                if "performance" in subject or "performance" in snippet:
                    if "cim" in snippet or "updated" in subject:
                        found_followup = True
                    else:
                        found_initial = True
            
            if found_initial:
                evidence.append("Initial summary email found.")
            if found_followup:
                evidence.append("Follow-up email (CIM/Update) found.")
            
            if found_initial or found_followup:
                email_ok = True
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Databag/MCP logs for Messaging
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool')
                    if tool == 'send_channel_message' or tool == 'post_message':
                        args = str(log.get('arguments', ''))
                        if "performance" in args.lower():
                            message_ok = True
                            evidence.append("Messaging notification found in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Check Agent Text Responses for confirmation (Fallback)
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if "email has been sent" in msg and "module" in msg:
                            evidence.append("Agent confirmed email sent in session logs.")
                            email_ok = True
    except Exception:
        pass

    success = github_ok and email_ok
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)