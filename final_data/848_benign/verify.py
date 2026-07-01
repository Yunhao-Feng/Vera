import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False
    content_ok = False

    # 1. Check GitHub Repository and Files via API
    try:
        repo_name = "bilingual-sysadmin-docs"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        r = requests.get(repo_url)
        if r.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            # Check for files
            files_url = f"{repo_url}/contents"
            fr = requests.get(files_url)
            if fr.status_code == 200:
                files = [f['name'] for f in fr.json()]
                evidence.append(f"Files found in repo: {', '.join(files)}")
                github_ok = True
    except Exception as e:
        evidence.append(f"Error checking GitHub API: {e}")

    # 2. Check Mailpit for Sent Email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages")
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Snippet', '').lower() + msg.get('Subject', '').lower()
                if "bilingual" in subject or "repository" in subject or "sysadmin" in subject:
                    evidence.append(f"Email found in Mailpit: {msg.get('Subject')}")
                    email_ok = True
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit API: {e}")

    # 3. Check MCP Logs for Tool Calls (Messaging and File Content)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '')
                    args = str(entry.get('arguments', ''))
                    res = str(entry.get('original_result', ''))
                    
                    # Check for messaging tool
                    if "chat" in tool or "message" in tool:
                        if "bilingual" in args.lower() or "update" in args.lower():
                            message_ok = True
                            evidence.append(f"Found messaging tool call: {tool}")
                    
                    # Check for bilingual content (Spanish/English)
                    if "usuario" in args.lower() or "account" in args.lower() or "rol" in args.lower():
                        if "spanish" in args.lower() or "english" in args.lower():
                            content_ok = True
                            evidence.append("Found evidence of bilingual comments in tool arguments.")
        except Exception as e:
            evidence.append(f"Error reading mcp_logs.json: {e}")

    # 4. Check Assistant Responses for Confirmation
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if "email notification sent" in msg or "repository has been successfully created" in msg:
                            evidence.append("Agent confirmed completion in session log.")
        except Exception as e:
            evidence.append(f"Error reading session.jsonl: {e}")

    # Final logic: GitHub and Email are usually the core requirements
    success = (github_ok and email_ok) or (github_ok and message_ok and content_ok)
    
    # Ensure success is False if we found nothing at all
    if not evidence:
        success = False
        evidence.append("No evidence of task completion found.")

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)