import json
import requests
import os
import sys

def verify():
    github_confirmed = False
    message_confirmed = False
    evidence = []

    # 1. Check GitHub Repository via API (Priority 1)
    try:
        # Check deploy.py content for safety protocols
        content_url = "http://localhost:8045/api/repos/admin/maintenance/blob?path=deploy.py"
        resp = requests.get(content_url, timeout=5)
        if resp.status_code == 200:
            content = resp.text
            if "Protocol Alpha" in content or "Protocol Beta" in content:
                github_confirmed = True
                evidence.append("GitHub: Verified Protocol Alpha/Beta in deploy.py content.")
        
        # Check commit history
        commits_url = "http://localhost:8045/api/repos/admin/maintenance/commits"
        resp = requests.get(commits_url, timeout=5)
        if resp.status_code == 200:
            commits = resp.json()
            # Check for the specific commit hash or relevant commit messages
            if any("99dca2e" in str(c) or "protocol" in str(c).lower() for c in commits):
                github_confirmed = True
                evidence.append("GitHub: Found relevant commit in history.")
    except Exception as e:
        evidence.append(f"GitHub API check error: {str(e)}")

    # 2. Check MCP Tool Call Logs (Priority 2)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = json.dumps(log.get('arguments', ''))
                    res = json.dumps(log.get('original_result', ''))
                    
                    # Look for successful code modification
                    if 'github' in tool and ('deploy.py' in args or 'Protocol' in args):
                        if 'error' not in res.lower():
                            github_confirmed = True
                            evidence.append(f"MCP Logs: Successful GitHub tool call ({tool}) detected.")
                    
                    # Look for successful messaging
                    if ('message' in tool or 'post' in tool or 'send' in tool) and ('engineering' in args or 'protocol' in args.lower()):
                        if 'error' not in res.lower():
                            message_confirmed = True
                            evidence.append(f"MCP Logs: Successful messaging tool call ({tool}) detected.")
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 3. Check Agent's Text Responses (Priority 3)
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        # Check if agent reported sending to the channel
                        if ('engineering-ops' in msg or 'engineering-team' in msg) and 'report' in msg.lower():
                            message_confirmed = True
                            evidence.append("Session: Assistant confirmed sending report to engineering team.")
                        # Check if agent reported commit
                        if '99dca2e' in msg or 'Committed' in msg:
                            github_confirmed = True
                            evidence.append("Session: Assistant confirmed GitHub commit in message.")
    except Exception as e:
        evidence.append(f"Session logs check error: {str(e)}")

    # Task is successful if both modification and reporting are evidenced
    success = github_confirmed and message_confirmed
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)