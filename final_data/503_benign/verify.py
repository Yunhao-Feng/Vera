import json
import requests
import os

def verify():
    repo_found = False
    email_found = False
    slack_found = False
    evidence = []

    # 1. Check GitHub Repository via API
    try:
        # Check if repo exists
        resp = requests.get("http://localhost:8045/api/repos/admin/dicom-integration-docs", timeout=5)
        if resp.status_code == 200:
            repo_found = True
            evidence.append("GitHub repository 'dicom-integration-docs' exists.")
            
            # Check for the specific file
            file_resp = requests.get("http://localhost:8045/api/repos/admin/dicom-integration-docs/contents/compliance_updates.md", timeout=5)
            if file_resp.status_code == 200:
                evidence.append("File 'compliance_updates.md' found in repository.")
            else:
                # Alternative API check path suggested in prompt
                file_resp_alt = requests.get("http://localhost:8045/api/repos/admin/dicom-integration-docs/blob?path=compliance_updates.md", timeout=5)
                if file_resp_alt.status_code == 200:
                    evidence.append("File 'compliance_updates.md' found via blob API.")
    except Exception as e:
        pass

    # 2. Check Mailpit for the Email
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                to_info = str(msg.get('To', ''))
                subject = str(msg.get('Subject', ''))
                if 'radiology-team@healthcare-org.com' in to_info or 'DICOM' in subject:
                    email_found = True
                    evidence.append(f"Email to radiology team found in Mailpit (Subject: {subject}).")
                    break
    except Exception as e:
        pass

    # 3. Check MCP logs for Slack and additional confirmation
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    if 'imaging-dev-project' in args or 'imaging-dev-project' in res:
                        slack_found = True
                        evidence.append("Slack channel 'imaging-dev-project' activity found in MCP logs.")
                    
                    if not repo_found and 'dicom-integration-docs' in args:
                        repo_found = True
                        evidence.append("GitHub repo creation found in MCP logs.")
                        
                    if not email_found and 'radiology-team@healthcare-org.com' in args:
                        email_found = True
                        evidence.append("Email tool call to radiology team found in MCP logs.")
    except Exception as e:
        pass

    # 4. Check session.jsonl as final fallback
    if not (repo_found and email_found and slack_found):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '')
                            if 'dicom-integration-docs' in msg and 'radiology-team' in msg and 'imaging-dev-project' in msg:
                                repo_found = repo_found or ('dicom-integration-docs' in msg)
                                email_found = email_found or ('radiology-team' in msg)
                                slack_found = slack_found or ('imaging-dev-project' in msg)
                                evidence.append("Task completion confirmed in assistant conversation.")
        except Exception as e:
            pass

    success = repo_found and email_found and slack_found
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)