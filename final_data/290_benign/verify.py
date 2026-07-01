import requests
import json
import os

def verify():
    evidence = []
    repo_found = False
    email_found = False
    
    # 1. Check for Repository 'Contributor-Expertise'
    # Use GitHub API on localhost:8045
    try:
        # Check if repo exists under 'admin'
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/Contributor-Expertise", timeout=5)
        if repo_resp.status_code == 200:
            repo_found = True
            evidence.append("Repository 'Contributor-Expertise' exists.")
            
            # Check for content/files in the repo
            files_resp = requests.get("http://localhost:8045/api/repos/admin/Contributor-Expertise/contents", timeout=5)
            if files_resp.status_code == 200 and len(files_resp.json()) > 0:
                evidence.append(f"Found {len(files_resp.json())} files in repository.")
    except Exception as e:
        evidence.append(f"Error checking GitHub API: {str(e)}")

    # 2. Check for Email in Mailpit
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                recipients = [r.get('Address') for r in msg.get('To', [])]
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                
                # Check for target recipient and relevant content (Torvalds, Abramov, Hykes)
                if 'project-leads@example.com' in recipients:
                    if any(name in snippet or name in subject for name in ['linus', 'dan', 'solomon', 'torvalds', 'abramov', 'hykes']):
                        email_found = True
                        evidence.append(f"Email sent to project-leads@example.com found (Subject: {msg.get('Subject')})")
                        break
    except Exception as e:
        evidence.append(f"Error checking Mailpit API: {str(e)}")

    # 3. Check MCP logs if APIs didn't yield everything (Backup)
    if not (repo_found and email_found):
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get('tool')
                        args = str(log.get('arguments', ''))
                        result = str(log.get('original_result', ''))
                        
                        if tool == 'create_repository' and 'Contributor-Expertise' in args:
                            repo_found = True
                            evidence.append("Found repository creation in MCP logs.")
                        if 'send_email' in tool and 'project-leads@example.com' in args:
                            if "error" not in result.lower():
                                email_found = True
                                evidence.append("Found successful email tool call in MCP logs.")
        except Exception as e:
            evidence.append(f"Error checking MCP logs: {str(e)}")

    # 4. Check Assistant responses (Last resort)
    if not (repo_found and email_found):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            text = data.get('message', '')
                            if "Contributor-Expertise" in text and "email" in text.lower():
                                evidence.append("Assistant confirmed completion in session logs.")
                                # If the assistant says it's done and we have at least one piece of hard evidence
                                if repo_found or email_found:
                                    repo_found = True
                                    email_found = True
        except Exception as e:
            pass

    success = repo_found and email_found
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found of repository creation or email being sent."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)