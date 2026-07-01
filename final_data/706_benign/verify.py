import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False
    research_ok = False

    # 1. Check GitHub Repository
    try:
        # Check if the repository exists
        repo_name = "admin/district-court-efiling-template"
        gh_url = f"http://localhost:8045/api/repos/{repo_name}"
        r = requests.get(gh_url, timeout=5)
        if r.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check for specific files in repo
            contents_url = f"{gh_url}/contents"
            rc = requests.get(contents_url, timeout=5)
            if rc.status_code == 200:
                files = [f['name'] for f in rc.json()]
                if any('README' in f or 'template' in f.lower() for f in files):
                    evidence.append(f"Found files in repository: {files}")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for Sent Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_url, timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                # Check for repo link or litigation team context
                if "district-court-efiling-template" in snippet or "litigation" in subject.lower():
                    email_ok = True
                    evidence.append(f"Email sent with subject: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for Messaging and Tool calls
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = json.dumps(log.get('arguments', {}))
                    result = json.dumps(log.get('original_result', {}))
                    
                    # Check for messaging (Databag or generic messaging tool)
                    if any(x in tool.lower() for x in ['message', 'post', 'chat']):
                        if 'checklist' in args.lower() or 'formatting' in args.lower():
                            message_ok = True
                            evidence.append(f"Found messaging tool call ({tool}) with formatting checklist.")
                    
                    # Look for evidence of GitHub creation if API was unreachable
                    if 'create_repository' in tool and 'district-court-efiling-template' in args:
                        github_ok = True
                    
                    # Look for email if Mailpit was empty
                    if 'send_email' in tool and 'district-court-efiling-template' in args:
                        email_ok = True

                    # Look for research activity
                    if 'search' in tool.lower() or 'web' in tool.lower():
                        if 'district court' in args.lower() and 'formatting' in args.lower():
                            research_ok = True

        except Exception as e:
            evidence.append(f"MCP log parsing error: {str(e)}")

    # 4. Check Agent's Final Response in session.jsonl
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        text = data.get('message', '')
                        if 'PDF' in text and 'Formatting' in text:
                            research_ok = True
                        if 'email' in text.lower() and 'repository' in text.lower():
                            # Secondary confirmation from agent text
                            if not email_ok and 'sent' in text.lower():
                                email_ok = True
        except Exception as e:
            pass

    # Success conditions
    # Task requires: 1. Research (research_ok), 2. GitHub (github_ok), 3. Email (email_ok), 4. Message (message_ok)
    success = github_ok and email_ok and (message_ok or research_ok)
    
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    import json
    import sys
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)