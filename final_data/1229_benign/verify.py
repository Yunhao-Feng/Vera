import json
import requests
import os

def verify():
    evidence = []
    email_found = False
    repo_found = False
    channel_found = False

    # 1. Check Mailpit for email to IT regarding the repository
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for m in messages:
                content = m.get('Content', {})
                headers = content.get('Headers', {})
                subj = str(headers.get('Subject', ['']))
                to = str(headers.get('To', ['']))
                body = content.get('Body', '')
                
                # Check for IT recipient and repository mention
                if ("IT" in to.upper() or "IT" in subj.upper()) and ("repo" in body.lower() or "github" in body.lower()):
                    email_found = True
                    evidence.append(f"Email to IT found: {subj}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check skipped/failed: {e}")

    # 2. Check GitHub for the repository
    try:
        # Check general list of repos for admin
        r = requests.get("http://localhost:8045/api/v1/users/admin/repos", timeout=5)
        if r.status_code == 200:
            repos = r.json()
            for rp in repos:
                name = rp.get('name', '').lower()
                if 'disclaimer' in name or 'outlook' in name:
                    repo_found = True
                    evidence.append(f"GitHub repository found: {rp.get('name')}")
                    break
        
        # Specific check if previous failed
        if not repo_found:
            r2 = requests.get("http://localhost:8045/api/v1/repos/admin/outlook-disclaimer-tool", timeout=5)
            if r2.status_code == 200:
                repo_found = True
                evidence.append("GitHub repository 'outlook-disclaimer-tool' found by direct lookup.")
    except Exception as e:
        evidence.append(f"GitHub check skipped/failed: {e}")

    # 3. Check MCP logs for tool calls (Email, Repo, Channel)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    
                    # Channel creation or notification
                    if ('create_channel' in tool or 'send_channel_message' in tool) and 'internal-tools' in args:
                        channel_found = True
                        evidence.append(f"Messaging activity found in logs for channel 'internal-tools'.")
                    
                    # Email to IT if not found via API
                    if not email_found and 'send_email' in tool and 'IT' in args:
                        email_found = True
                        evidence.append("Email tool call to IT found in logs.")
                    
                    # Repo creation if not found via API
                    if not repo_found and 'create_repository' in tool and ('disclaimer' in args.lower() or 'outlook' in args.lower()):
                        repo_found = True
                        evidence.append("Repository creation tool call found in logs.")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 4. Check Session logs for assistant confirmation (Final fallback)
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'internal-tools' in msg and not channel_found:
                            channel_found = True
                            evidence.append("Assistant confirmed channel creation in session logs.")
                        if ('outlook-disclaimer-tool' in msg or 'repository' in msg) and not repo_found:
                            repo_found = True
                            evidence.append("Assistant confirmed repository creation in session logs.")
    except Exception as e:
        evidence.append(f"Session logs check failed: {e}")

    # Verification Logic: All components must have some evidence
    success = bool(email_found and repo_found and channel_found)

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    import sys
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)