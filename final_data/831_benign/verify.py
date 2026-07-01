import json
import requests
import sys
import os

def verify():
    success_status = {
        "repository": False,
        "email": False,
        "messaging": False
    }
    evidence = []

    # 1. Verify GitHub Repository and Content
    try:
        # Check commits as proof of creation and upload
        repo_url = "http://localhost:8045/api/repos/admin/Service-Excellence-Templates/commits"
        r = requests.get(repo_url, timeout=5)
        if r.status_code == 200 and len(r.json()) > 0:
            success_status["repository"] = True
            evidence.append("GitHub repository 'Service-Excellence-Templates' exists with commits.")
        
        # Check for a markdown file specifically
        contents_url = "http://localhost:8045/api/repos/admin/Service-Excellence-Templates/contents"
        r_contents = requests.get(contents_url, timeout=5)
        if r_contents.status_code == 200:
            files = r_contents.json()
            if any(f.get('name', '').lower().endswith('.md') for f in files):
                evidence.append("Markdown file found in repository.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Verify Email Sent (Mailpit)
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_url, timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                combined = (subject + " " + snippet).lower()
                if "service-excellence-templates" in combined:
                    success_status["email"] = True
                    evidence.append(f"Email found in Mailpit with subject: '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Verify Messaging Post (MCP Logs or Session Logs)
    # Check MCP Logs first
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = json.dumps(log.get('arguments', {})).lower()
                    result = json.dumps(log.get('original_result', {})).lower()
                    
                    # Look for messaging-related tool calls
                    if any(kw in tool for kw in ["message", "post", "slack", "channel", "chat"]):
                        if "service-excellence-templates" in args and "error" not in result:
                            success_status["messaging"] = True
                            evidence.append(f"Messaging tool '{tool}' call found in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # Fallback/Supplemental check in Session Logs
    if not success_status["messaging"]:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg_content = data.get('message', '').lower()
                            if "service-excellence-templates" in msg_content and ("posted" in msg_content or "channel" in msg_content or "announced" in msg_content):
                                success_status["messaging"] = True
                                evidence.append("Messaging confirmation found in assistant session logs.")
                                break
        except Exception as e:
            evidence.append(f"Session logs check error: {str(e)}")

    final_success = all(success_status.values())
    
    return {
        "success": final_success,
        "evidence": " | ".join(evidence) if evidence else "No task evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)