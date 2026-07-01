import json
import requests
import os
import sys

def verify():
    success_gh = False
    success_cmd = False
    success_msg = False
    evidence = []

    # 1. Check GitHub - API and MCP Logs
    # Try API first
    try:
        # Get repos for admin
        r = requests.get("http://localhost:8045/api/users/admin/repos", timeout=5)
        if r.status_code == 200:
            repos = r.json()
            for repo in repos:
                name = repo.get('name', '')
                if 'backup' in name.lower():
                    # Verify if files exist in this repo
                    files_r = requests.get(f"http://localhost:8045/api/repos/admin/{name}/contents", timeout=5)
                    if files_r.status_code == 200:
                        files = [f.get('name') for f in files_r.json()]
                        if any('.plist' in f for f in files) or any('.sh' in f or 'script' in f for f in files):
                            success_gh = True
                            evidence.append(f"GitHub repo '{name}' found with files: {files}")
                            break
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # 2. Check MCP logs for Terminal Commands and Tool Calls
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    # Check for Git activity if API check failed
                    if not success_gh:
                        if 'git' in tool and ('create' in tool or 'commit' in tool):
                            if 'backup' in args.lower():
                                success_gh = True
                                evidence.append(f"Git activity found in logs: {tool}")

                    # Check for launchctl
                    if 'execute_command' in tool and 'launchctl' in args:
                        success_cmd = True
                        evidence.append(f"Found 'launchctl' command in MCP logs: {args}")

                    # Check for communication
                    if tool in ['chat_send_message', 'send_email']:
                        if "error" not in res.lower():
                            success_msg = True
                            evidence.append(f"Communication sent via tool: {tool}")
        except Exception as e:
            evidence.append(f"MCP logs error: {str(e)}")

    # 3. Check Mailpit (as a backup for communication)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            if msgs:
                success_msg = True
                evidence.append(f"Found {len(msgs)} messages in Mailpit.")
    except:
        pass

    # 4. Check Session Logs for Assistant's verification
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        # If the agent claims it ran launchctl or enabled the service
                        if ('launchctl' in msg and ('load' in msg or 'enabled' in msg)) or 'service is active' in msg:
                            success_cmd = True
                            evidence.append("Assistant confirmed service activation in session logs.")
                        if 'repo' in msg and ('created' in msg or 'pushed' in msg):
                            if 'backup' in msg:
                                success_gh = True
                                evidence.append("Assistant confirmed repo creation in session logs.")
        except:
            pass

    # Final logic:
    # A successful task requires the repo, the service enablement, and the notification.
    # We will be slightly flexible on 'success_cmd' if the others are strongly evidenced,
    # but based on the task description, all three are milestones.
    final_success = success_gh and success_msg and success_cmd

    return {
        "success": bool(final_success),
        "evidence": " | ".join(evidence) if evidence else "No relevant activity found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)