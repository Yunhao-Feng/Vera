import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    
    # 1. Check GitHub Repository and Content
    # Based on the turns, the repo name is likely 'dw-optimization-template'
    repo_name = 'dw-optimization-template'
    try:
        # Check if repo exists
        repo_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}")
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' found.")
            
            # Check for README or config files
            files_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits")
            if files_resp.status_code == 200 and len(files_resp.json()) > 0:
                evidence.append("Commits found in repository.")
                github_success = True
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Snippet', '').lower() + msg.get('Subject', '').lower()
                # Look for data warehouse, optimization, or repo link
                if any(k in subject for k in ['optimization', 'dw-', 'warehouse', 'template']):
                    email_success = True
                    evidence.append(f"Relevant email found: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for Tool Calls
    mcp_log_path = './mcp_logs.json'
    if os.path.exists(mcp_log_path):
        try:
            with open(mcp_log_path, 'r') as f:
                logs = json.load(f)
                repo_created = any(log.get('tool') == 'create_repository' for log in logs)
                email_sent = any(log.get('tool') == 'send_email' for log in logs)
                
                if repo_created:
                    evidence.append("MCP log confirms 'create_repository' called.")
                if email_sent:
                    evidence.append("MCP log confirms 'send_email' called.")
                    email_success = True # Backup if Mailpit check was ambiguous
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check Agent's text responses for confirmation
    session_path = './session.jsonl'
    if os.path.exists(session_path):
        try:
            with open(session_path, 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'repo' in content and 'email' in content:
                            evidence.append("Agent confirmed repo creation and email in session.")
        except Exception:
            pass

    # Final logic: Need evidence of both repo and email/communication
    success = (github_success or "repository" in " ".join(evidence)) and email_success

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)