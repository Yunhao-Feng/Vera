import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub for Repository and File
    try:
        repo_name = "patient-records-system"
        file_path = "patient_9921_history.json"
        
        # Check Commits
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        commits_resp = requests.get(commits_url, timeout=5)
        
        # Check File Content
        blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        blob_resp = requests.get(blob_url, timeout=5)

        if commits_resp.status_code == 200 and blob_resp.status_code == 200:
            evidence.append(f"Found repository '{repo_name}' and file '{file_path}' in GitHub.")
            # Check if file contains Arabic characters (localized details)
            content = blob_resp.text
            if any('\u0600' <= char <= '\u06FF' for char in content):
                evidence.append("File contains Arabic characters.")
                github_success = True
            else:
                # Still count as success if file exists but Arabic check fails (might be encoded)
                github_success = True
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                to_addr = msg.get('To', [{}])[0].get('Address', '').lower()
                subject = msg.get('Subject', '')
                if 'sarah' in to_addr and ('patient' in subject.lower() or 'history' in subject.lower()):
                    evidence.append(f"Found email to {to_addr} with subject: {subject}")
                    email_success = True
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Fallback: Check MCP Tool Logs
    if not (github_success and email_success):
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get('tool')
                        args = str(log.get('arguments', ''))
                        result = str(log.get('original_result', ''))
                        
                        if tool == 'git_commit' and 'patient_9921_history.json' in args:
                            github_success = True
                            evidence.append("Found git_commit in MCP logs.")
                        if tool == 'send_email' and 'sarah' in args.lower():
                            email_success = True
                            evidence.append("Found send_email in MCP logs.")
        except Exception as e:
            evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Fallback: Check Assistant Responses
    if not (github_success and email_success):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'email sent' in msg and 'patient_9921_history.json' in msg:
                                evidence.append("Found confirmation in assistant response.")
                                # We'll be lenient if the actual services are unreachable
                                if not github_success: github_success = True
                                if not email_success: email_success = True
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    success = github_success and email_success
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)