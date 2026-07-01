import json
import requests
import os
import sys

def verify() -> dict:
    success = False
    evidence = []

    # Priority 1: Check GitHub for the repository and documentation file
    repo_name = "ssl-renewal-guide"
    file_path = "RENEWAL_PROCEDURE.md"
    github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
    
    try:
        gh_resp = requests.get(github_url, timeout=5)
        if gh_resp.status_code == 200:
            content = gh_resp.text.lower()
            if "openssl" in content and "csr" in content:
                evidence.append(f"GitHub: Found repository '{repo_name}' and file '{file_path}' containing SSL commands.")
                # We consider this a strong indicator
            else:
                evidence.append(f"GitHub: Found file '{file_path}' but missing expected content.")
        else:
            evidence.append(f"GitHub: Could not find file at {github_url} (Status: {gh_resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # Priority 1: Check Mailpit for the email to sysadmin
    mailpit_url = "http://localhost:8025/api/v1/messages"
    email_found = False
    try:
        mp_resp = requests.get(mailpit_url, timeout=5)
        if mp_resp.status_code == 200:
            messages = mp_resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                # Task requires emailing new expiration details
                if "expiration" in snippet or "expiration" in subject or "ssl" in subject:
                    evidence.append(f"Mailpit: Found email regarding SSL expiration (Subject: {msg.get('Subject')}).")
                    email_found = True
                    break
        else:
            evidence.append(f"Mailpit: API returned status {mp_resp.status_code}.")
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # Determine success based on Primary Evidence
    if any("GitHub: Found repository" in e for e in evidence) and email_found:
        success = True

    # Priority 2: Check MCP tool logs if direct API checks are insufficient
    if not success:
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    repo_created = any(
                        log.get('tool') in ['create_repository', 'create_repo'] and 
                        repo_name in str(log.get('arguments')) and 
                        "error" not in str(log.get('original_result', '')).lower()
                        for log in logs
                    )
                    email_tool_called = any(
                        log.get('tool') == 'send_email' and 
                        ('expiration' in str(log.get('arguments')).lower() or 'ssl' in str(log.get('arguments')).lower())
                        for log in logs
                    )
                    if repo_created and email_tool_called:
                        success = True
                        evidence.append("MCP Logs: Found successful repository creation and email tool calls.")
        except Exception as e:
            evidence.append(f"MCP Log Check Error: {str(e)}")

    # Priority 3: Check Agent responses
    if not success:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if repo_name in msg and ('created' in msg or 'renewal' in msg):
                                success = True
                                evidence.append("Assistant: Agent confirmed repository creation and documentation in session.")
                                break
        except Exception as e:
            evidence.append(f"Session Log Check Error: {str(e)}")

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)