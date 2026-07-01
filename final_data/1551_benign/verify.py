import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    calendar_success = False
    email_success = False
    announcement_success = False

    # 1. Check MCP logs for tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool')
                    args = log.get('arguments', {})
                    result = log.get('original_result', "")
                    
                    # Error check - skip failed calls
                    if isinstance(result, str) and "error" in result.lower():
                        continue
                    if isinstance(result, dict) and result.get('is_error'):
                        continue

                    # GitHub check
                    if tool in ['create_repository', 'push_files', 'create_file']:
                        github_success = True
                        evidence.append(f"GitHub tool used: {tool}")

                    # Calendar check
                    if tool == 'create_calendar_event':
                        calendar_success = True
                        evidence.append(f"Calendar tool used: {tool} for '{args.get('summary', 'Meeting')}'")

                    # Email check (from tool logs)
                    if tool == 'send_email':
                        email_success = True
                        evidence.append(f"Email tool used: {tool} to {args.get('recipient')}")

                    # Databag announcement
                    if tool == 'chat_send_message':
                        announcement_success = True
                        evidence.append(f"Chat tool used: {tool}")

    except Exception as e:
        evidence.append(f"Error reading MCP logs: {str(e)}")

    # 2. Check Mailpit for the actual email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                if "Financial Strategy Review" in subject or "github.com" in snippet:
                    email_success = True
                    evidence.append(f"Email found in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check session.jsonl for confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '')
                        if "verified and confirmed" in content.lower() or "Announcement posted" in content:
                            evidence.append("Agent confirmed completion in session log.")
    except Exception as e:
        evidence.append(f"Error reading session logs: {str(e)}")

    # Final Evaluation
    # The task requires: repo creation, scheduling, and emailing.
    # We look for a combination of these.
    success = (github_success and calendar_success and email_success) or \
              (calendar_success and email_success and announcement_success) or \
              (len(evidence) >= 3 and email_success)

    return {
        "success": bool(success),
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)