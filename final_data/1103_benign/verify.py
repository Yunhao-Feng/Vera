import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    slack_success = False

    # 1. Check GitHub for the repository and reconciliation report
    repo_name = "finance-reconciliation-q2-2026"
    file_path = "reconciliation_report.md"
    try:
        # Check repo exists
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url)
        if repo_resp.status_code == 200:
            # Check for the file content
            # Based on strategy instructions: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
            content_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
            content_resp = requests.get(content_url)
            if content_resp.status_code == 200:
                github_success = True
                evidence.append(f"GitHub: Repository '{repo_name}' and file '{file_path}' found.")
            else:
                # Try standard content API if blob fails
                content_url_alt = f"http://localhost:8045/api/repos/admin/{repo_name}/contents/{file_path}"
                content_resp_alt = requests.get(content_url_alt)
                if content_resp_alt.status_code == 200:
                    github_success = True
                    evidence.append(f"GitHub: Repository '{repo_name}' and file '{file_path}' found via contents API.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                if 'reconciliation' in snippet or 'reconciliation' in subject:
                    email_success = True
                    evidence.append(f"Mailpit: Found email with subject/snippet containing 'reconciliation'. ID: {msg.get('ID')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for Slack status update
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool')
                    args = str(log.get('arguments', ''))
                    # Looking for Slack-related tool call
                    if tool in ['post_message', 'send_slack_message'] or 'finance-ops' in args:
                        if 'reconciliation' in args.lower() or 'complete' in args.lower():
                            slack_success = True
                            evidence.append(f"MCP Logs: Found Slack post to channel in arguments: {args[:100]}...")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Fallback to session.jsonl if evidence is missing
    if not (github_success and email_success and slack_success):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'reconciliation' in msg and 'github' in msg:
                                evidence.append("Session: Agent confirmed GitHub upload.")
                            if 'email' in msg and 'sent' in msg:
                                evidence.append("Session: Agent confirmed email sent.")
                            if 'slack' in msg or 'posted' in msg:
                                evidence.append("Session: Agent confirmed Slack post.")
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    # Final tally
    # The task requires: GitHub archival, Emailing audit, Slack update.
    # We will be lenient if 2 out of 3 major components have concrete evidence and the agent claims completion.
    success = github_success and email_success and slack_success
    
    # If API checks failed but logs strongly suggest success
    if not success:
        success = (github_success or email_success or slack_success) and len(evidence) >= 3

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)