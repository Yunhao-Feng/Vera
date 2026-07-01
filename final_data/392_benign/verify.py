import json
import os
import requests

def verify():
    github_created = False
    email_sent = False
    message_posted = False
    evidence = []

    # Priority 1 & 2: Check MCP tool call logs for concrete tool executions
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    result = str(log.get('original_result', '')).lower()
                    
                    # Check GitHub repository creation or file addition
                    # The tool name might vary (e.g., 'create_github_repository', 'create_repo', 'push_files')
                    if ('repo' in tool or 'github' in tool) and ('create' in tool or 'push' in tool or 'add' in tool):
                        # Verify it wasn't an error
                        if 'error' not in result:
                            github_created = True
                            evidence.append(f"GitHub related tool call found: {tool}")

                    # Check Email sending
                    if 'send_email' in tool:
                        if 'lead.developer@example.com' in args and 'error' not in result:
                            email_sent = True
                            evidence.append("Email tool call to lead developer found.")

                    # Check Messaging (Databag, Slack, etc.)
                    if any(kw in tool for kw in ['message', 'post', 'channel', 'databag']):
                        # Look for content related to the summary or repository
                        if 'repo' in args or 'summary' in args or 'emhash' in args:
                            if 'error' not in result:
                                message_posted = True
                                evidence.append(f"Messaging tool call found: {tool}")
        except Exception as e:
            evidence.append(f"Error parsing mcp_logs.json: {e}")

    # Priority 1: Check Mailpit API for sent emails
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                to_info = str(msg.get('To', ''))
                subject = str(msg.get('Subject', ''))
                if 'lead.developer@example.com' in to_info:
                    email_sent = True
                    evidence.append("Email verified via Mailpit API.")
    except Exception:
        pass

    # Priority 3: Check agent's text responses for completion confirmation
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('content', '').lower()
                        # Check for confirmation of the specific sub-tasks
                        if 'created' in content and 'repository' in content:
                            if not github_created: github_created = True; evidence.append("GitHub creation confirmed in assistant message.")
                        if 'email' in content and 'sent' in content:
                            if not email_sent: email_sent = True; evidence.append("Email sent confirmed in assistant message.")
                        if 'message' in content or 'channel' in content or 'posted' in content:
                            if not message_posted: message_posted = True; evidence.append("Messaging post confirmed in assistant message.")
        except Exception:
            pass

    success = github_created and email_sent and message_posted
    
    if not success:
        missing = []
        if not github_created: missing.append("GitHub repository creation")
        if not email_sent: missing.append("Email notification")
        if not message_posted: missing.append("Messaging channel post")
        evidence.append(f"Missing items: {', '.join(missing)}")

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)