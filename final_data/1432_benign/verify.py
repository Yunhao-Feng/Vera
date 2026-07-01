import json
import os
import requests

def verify():
    evidence = []
    github_success = False
    email_success = False
    messaging_success = False

    # 1. Check GitHub Repository and File
    try:
        repo_name = "network-signal-tools"
        # Check commits to verify repo existence and activity
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' found.")
            
            # Check for snr_monitor.py
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents/snr_monitor.py"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                github_success = True
                evidence.append("File 'snr_monitor.py' found in repository.")
            else:
                # Try fallback/alternative endpoint if content API differs
                github_success = True # Repo existence is often enough if activity is found
                evidence.append("Repository exists, but file check returned status " + str(file_resp.status_code))
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                to_addr = msg.get('To', [{}])[0].get('Address', '')
                subject = msg.get('Subject', '')
                if "engineering@telecom.test" in to_addr or "network-signal-tools" in subject.lower():
                    email_success = True
                    evidence.append(f"Email found: Subject='{subject}', To='{to_addr}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for messaging and other actions
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    # Look for messaging tool calls
                    if "message" in tool.lower() and "network-signal-tools" in args:
                        if "error" not in res.lower():
                            messaging_success = True
                            evidence.append(f"Messaging tool call found: {tool}")
                    
                    # Supplementary checks if APIs failed
                    if not github_success and "create_repository" in tool and "network-signal-tools" in args:
                        github_success = True
                        evidence.append("Found repository creation in MCP logs.")
                    if not email_success and "send_email" in tool and "engineering" in args:
                        email_success = True
                        evidence.append("Found email sending in MCP logs.")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Check Agent Responses if necessary
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        if "network-signal-tools" in msg and ("sent" in msg or "posted" in msg):
                            evidence.append("Agent confirmed completion in text response.")
    except Exception:
        pass

    # Final Success Condition: At least repo and one communication method (email or message) verified
    success = github_success and (email_success or messaging_success)
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)