import json
import requests
import os
import sys

def verify():
    evidence = []
    github_upload_confirmed = False
    slack_notification_confirmed = False

    # Check GitHub via API
    # Since the exact repo name isn't known, we search or check common patterns
    try:
        # Gitea search endpoint
        response = requests.get("http://localhost:8045/api/v1/repos/search", timeout=5)
        if response.status_code == 200:
            repos = response.json().get('data', [])
            for repo in repos:
                name = repo.get('name', '').lower()
                if 'log' in name or 'archive' in name:
                    github_upload_confirmed = True
                    evidence.append(f"GitHub repository found: {repo.get('full_name')}")
                    break
    except Exception:
        pass

    # Check MCP logs for tool calls (Priority 2)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = json.dumps(log.get('arguments', {}))
                    result = str(log.get('original_result', ''))
                    
                    # Look for GitHub repository creation or file addition
                    if 'github' in tool.lower() and ('repository' in tool.lower() or 'push' in tool.lower() or 'create' in tool.lower()):
                        if 'error' not in result.lower():
                            github_upload_confirmed = True
                            evidence.append(f"Successful GitHub tool call: {tool}")

                    # Look for Databag message (Slack notification)
                    if 'databag' in tool.lower() and 'send' in tool.lower():
                        if 'ops-updates' in args or 'repo' in args.lower() or 'saved' in args.lower():
                            if 'error' not in result.lower():
                                slack_notification_confirmed = True
                                evidence.append("Successful Databag notification sent to team.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # Check Assistant Messages (Priority 3)
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        # Look for confirmation of the final step
                        if 'ops-updates' in msg and ('link' in msg.lower() or 'repository' in msg.lower()):
                            slack_notification_confirmed = True
                            evidence.append("Assistant text confirms notification in ops-updates.")
                        if 'github.com' in msg.lower() or 'localhost:8045' in msg.lower():
                            github_upload_confirmed = True
        except Exception as e:
            evidence.append(f"Error reading session logs: {str(e)}")

    # The task requires both the upload and the notification
    success = github_upload_confirmed and slack_notification_confirmed

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of GitHub upload or Slack notification found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)