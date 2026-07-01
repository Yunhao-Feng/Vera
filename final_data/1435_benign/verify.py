import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    mail_success = False
    csr_found = False

    # 1. Check GitHub Repository and CSR file
    try:
        # Check commits to verify existence
        repo_url = "http://localhost:8045/api/repos/admin/Dev-Cert-Requests/commits"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            evidence.append("GitHub repository 'admin/Dev-Cert-Requests' exists and has commits.")
            github_success = True
            
            # Check for CSR file content (common names: project.csr, AlphaProject.csr, etc.)
            # Since I don't know the exact filename, I'll check MCP logs or just check for common pattern
            # Or better, check the repository file list if possible. 
            # The prompt suggests: /blob?path=<file>
            # Let's look at MCP logs first to find the filename
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        if log.get('tool') == 'github_create_or_update_file' or log.get('tool') == 'create_file':
                            args = log.get('arguments', {})
                            path = args.get('path', '')
                            if '.csr' in path.lower() or 'cert' in path.lower():
                                csr_found = True
                                evidence.append(f"Found CSR file creation in logs: {path}")
                                break
        else:
            evidence.append(f"GitHub repository check failed: {repo_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email to IT manager
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                to_info = msg.get('To', [{}])[0]
                to_address = to_info.get('Address', '')
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                
                if 'it-manager@alphaproject.local' in to_address:
                    if 'Dev-Cert-Requests' in snippet or 'Dev-Cert-Requests' in subject:
                        mail_success = True
                        evidence.append(f"Found email to IT manager: {to_address}")
                        break
            if not mail_success:
                evidence.append("Could not find relevant email in Mailpit.")
        else:
            evidence.append(f"Mailpit API returned status: {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check session logs for assistant confirmation (Priority 3)
    assistant_confirmed = False
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'email sent' in content and 'it-manager@alphaproject.local' in content:
                            assistant_confirmed = True
    except:
        pass

    # Final logic: GitHub repo must exist and Mail must be sent. 
    # CSR file creation is a strong indicator of the cert generation task.
    success = github_success and mail_success
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)