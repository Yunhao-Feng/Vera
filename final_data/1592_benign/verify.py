import json
import requests
import os

def verify():
    evidence = []
    github_file_created = False
    email_sent = False
    slack_posted = False

    # Priority 2: Check MCP Tool Call Logs for concrete actions
    mcp_logs_path = 'mcp_logs.json'
    repo_name = None
    file_path = None

    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = log.get('arguments', {})
                    result = str(log.get('original_result', ''))
                    
                    # Check for GitHub file creation
                    if 'github' in tool or 'create' in tool or 'push' in tool:
                        path = args.get('path', '')
                        if 'integrations/' in path:
                            github_file_created = True
                            file_path = path
                            repo_name = args.get('repository') or args.get('repo')
                            evidence.append(f"MCP: GitHub file created at {path}")

                    # Check for Email sending
                    if 'email' in tool or 'mail' in tool:
                        if 'public api' in str(args).lower() or 'integration' in str(args).lower():
                            email_sent = True
                            evidence.append(f"MCP: Email tool called to {args.get('to') or 'recipient'}")

                    # Check for Slack/Message posting
                    if any(x in tool for x in ['slack', 'message', 'post', 'databag']):
                        # Exclude getting/reading messages
                        if not any(x in tool for x in ['get', 'read', 'fetch', 'list']):
                            if 'public api' in str(args).lower() or 'integration' in str(args).lower():
                                slack_posted = True
                                evidence.append(f"MCP: Message posted to {args.get('channel') or 'channel'}")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # Priority 1: Check service APIs directly
    # Mailpit
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                if "public api" in subject or "integration" in subject or "public api" in snippet:
                    email_sent = True
                    evidence.append(f"Mailpit: Found email with subject '{msg.get('Subject')}'")
    except Exception:
        pass

    # GitHub API verification (if repo found from logs)
    if repo_name and file_path:
        try:
            # Try to get the file content directly
            # The prompt suggests: http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
            repo_path = repo_name if '/' in repo_name else f"admin/{repo_name}"
            url = f"http://localhost:8045/api/repos/{repo_path}/blob?path={file_path}"
            gh_resp = requests.get(url, timeout=2)
            if gh_resp.status_code == 200:
                github_file_created = True
                evidence.append(f"GitHub API: File verified at {file_path}")
        except Exception:
            pass

    # Priority 3: Agent's own confirmation in session logs
    session_path = 'session.jsonl'
    if os.path.exists(session_path):
        try:
            with open(session_path, 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'email' in msg and ('sent' in msg or 'delivered' in msg):
                            if 'slack' in msg or 'channel' in msg or 'posted' in msg:
                                if 'integrations' in msg or 'github' in msg:
                                    # This is a broad confirmation
                                    evidence.append("Session: Agent confirmed all tasks in text.")
        except Exception:
            pass

    # Success criteria: All three major delivery steps must be found
    success = github_file_created and email_sent and slack_posted
    
    # Final fallback: If we have very strong evidence of the steps but missed one API check due to naming, 
    # but the logs show the tool calls, we can be more lenient.
    if not success:
        # Check if we at least have 2/3 and the assistant confirmed it
        confirmed_in_text = any("Agent confirmed" in e for e in evidence)
        if confirmed_in_text and (github_file_created or email_sent or slack_posted):
             # If the agent says it's done and we see at least one tool call/API hit
             # we check logs more carefully for successful execution
             pass

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)