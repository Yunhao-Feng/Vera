import json
import requests
import os
import sys

def verify():
    evidence = []
    github_repo_found = False
    message_sent = False
    launchagent_configured = False

    # 1. GitHub API Check (Priority 1)
    try:
        # Check repository commits as per strategy
        repo_path = "admin/macos-sync-config"
        r = requests.get(f"http://localhost:8045/api/repos/{repo_path}/commits", timeout=5)
        if r.status_code == 200:
            github_repo_found = True
            evidence.append(f"GitHub repository '{repo_path}' verified via API commits.")
        
        # Check for specific files in the repo
        for f_path in ["sync_files.sh", "com.user.sync.plist"]:
            fr = requests.get(f"http://localhost:8045/api/repos/{repo_path}/blob?path={f_path}", timeout=5)
            if fr.status_code == 200:
                evidence.append(f"File '{f_path}' found in repository via API.")
    except Exception:
        pass

    # 2. MCP Tool Call Logs (Priority 2)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    if "error" not in res.lower():
                        # Check for GitHub-related tool calls
                        if any(k in tool for k in ['github', 'git']):
                            if any(k in args for k in ['macos-sync-config', 'sync_files.sh', 'com.user.sync.plist']):
                                github_repo_found = True
                                evidence.append(f"Successful GitHub/Git tool call found: {tool}")
                        
                        # Check for Messaging-related tool calls (Databag/Slack)
                        if any(k in tool for k in ['chat', 'message', 'slack', 'post', 'databag']):
                            if any(k in args for k in ['Infrastructure Updates', 'macos-sync-config']):
                                message_sent = True
                                evidence.append(f"Successful messaging tool call found: {tool}")
                        
                        # Check for LaunchAgent setup (launchctl or file placement)
                        if any(k in args for k in ['launchctl', 'LaunchAgents', 'com.user.sync.plist']):
                            launchagent_configured = True
                            evidence.append("LaunchAgent setup evidence found in tool arguments.")
        except Exception:
            pass

    # 3. Session Assistant Messages (Priority 3)
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        if 'macos-sync-config' in msg:
                            if any(k in msg.lower() for k in ['created', 'pushed', 'repo']):
                                if not github_repo_found:
                                    github_repo_found = True
                                    evidence.append("Assistant confirmed repository creation in session.")
                            if any(k in msg for k in ['Infrastructure Updates', 'sent', 'confirmed']):
                                if not message_sent:
                                    message_sent = True
                                    evidence.append("Assistant confirmed message sent in session.")
                        if 'LaunchAgent' in msg or 'plist' in msg:
                            launchagent_configured = True
        except Exception:
            pass

    # Final Task Completion Logic
    # The core requirements are the GitHub repo creation and the message to the lead.
    # LaunchAgent setup is a key step but often done via the file creation in the repo.
    success = github_repo_found and message_sent
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)