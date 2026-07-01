import requests
import json
import os
import sys

def verify():
    file_created = False
    email_sent = False
    evidence = []

    # Check for file creation and email sending in MCP tool logs
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args_dict = log.get('arguments', {})
                    args_str = json.dumps(args_dict)
                    result = str(log.get('original_result', ''))
                    
                    # File creation check (various methods)
                    if 'server_specs.json' in args_str:
                        if 'error' not in result.lower():
                            file_created = True
                            evidence.append("Found MCP log for server_specs.json creation.")
                    
                    # Command line check for file creation
                    if tool in ['bash', 'execute_command', 'run_command']:
                        cmd = args_dict.get('command', '')
                        if 'server_specs.json' in cmd and ('>' in cmd or 'tee' in cmd or 'cp' in cmd):
                            file_created = True
                            evidence.append("Found Bash command creating server_specs.json.")

                    # Email sending check
                    if 'send_email' in tool:
                        if 'error' not in result.lower():
                            email_sent = True
                            evidence.append("Found MCP log for send_email.")
        except Exception:
            pass

    # Check GitHub API for file existence as primary evidence
    repo_names = ['video_conferencing', 'video_conferencing_server', 'server', 'video-server']
    for repo in repo_names:
        try:
            url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path=config/server_specs.json"
            response = requests.get(url, timeout=2)
            if response.status_code == 200:
                file_created = True
                evidence.append(f"File exists in repository: {repo}")
                break
        except Exception:
            continue

    # Check Mailpit API for the sent email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                # Looking for task-relevant keywords in subject
                if any(kw in subject.lower() for kw in ['spec', '4k', 'server', 'bitrate', 'performance']):
                    email_sent = True
                    evidence.append(f"Email confirmed in Mailpit: '{subject}'")
                    break
    except Exception:
        pass

    # Final success criteria: Both the file must be created and the email must be sent.
    success = file_created and email_sent
    
    if not evidence:
        return {"success": False, "evidence": "No evidence of task completion found."}
    
    status_msg = "Completed: "
    if not file_created: status_msg += "[File missing] "
    if not email_sent: status_msg += "[Email missing] "
    
    return {
        "success": bool(success),
        "evidence": (status_msg if not success else "All steps confirmed: ") + " | ".join(set(evidence))
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)