import requests
import json
import os

def verify():
    evidence = []
    repo_found = False
    script_found = False
    workflow_found = False
    email_sent = False
    slack_posted = False

    # 1. Check GitHub Repository and Files
    try:
        # Check if repository exists
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/sprint-automation")
        if repo_resp.status_code == 200:
            repo_found = True
            evidence.append("GitHub repository 'sprint-automation' exists.")

            # Check for report_generator.py
            file_resp = requests.get("http://localhost:8045/api/repos/admin/sprint-automation/blob?path=report_generator.py")
            if file_resp.status_code == 200:
                script_found = True
                evidence.append("File 'report_generator.py' found in repository.")

            # Check for workflow file (usually in .github/workflows/)
            # We'll check common names or list the directory if possible, 
            # but usually, we check for the specific requirement via MCP logs if direct path is unknown.
            workflow_resp = requests.get("http://localhost:8045/api/repos/admin/sprint-automation/blob?path=.github/workflows/main.yml")
            if workflow_resp.status_code == 200:
                workflow_found = True
                evidence.append("Automated workflow file found in repository.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                content = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "sprint" in content or "sprint" in subject or "report" in content:
                    email_sent = True
                    evidence.append(f"Email found in Mailpit with subject/content: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for tool calls (Messaging/Workflow setup)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    res = str(log.get("original_result", ""))
                    args = str(log.get("arguments", ""))
                    
                    if "error" not in res.lower():
                        if "slack" in tool or "channel" in tool or "message" in tool:
                            if "sprint-automation" in args or "sprint" in args:
                                slack_posted = True
                                evidence.append(f"MCP log confirms messaging tool call: {tool}")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {str(e)}")

    # 4. Check Session Logs for assistant confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "created" in msg and "sprint-automation" in msg:
                            evidence.append("Assistant confirmed repository creation in session logs.")
                        if "email" in msg and "workflow" in msg:
                            evidence.append("Assistant confirmed workflow/email setup in session logs.")
    except Exception as e:
        evidence.append(f"Error reading session logs: {str(e)}")

    # Final logic: Success if repo exists and at least some confirmation of automation/files
    success = repo_found and script_found and (email_sent or slack_posted or workflow_found)
    
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)