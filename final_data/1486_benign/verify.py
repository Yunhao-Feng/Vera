import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    slack_success = False

    # 1. Check GitHub for the repository and commits
    try:
        # Check commits in the repository
        repo_name = "network-optimizations"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_success = True
                evidence.append(f"GitHub: Found {len(commits)} commits in '{repo_name}' repo.")
        
        # Check for specific configuration template file
        files_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
        resp_files = requests.get(files_url, timeout=5)
        if resp_files.status_code == 200:
            files = resp_files.json()
            if any("template" in f['name'].lower() or "5g" in f['name'].lower() for f in files):
                evidence.append("GitHub: Found configuration template file.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email summary
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                if "5g" in subject or "network slicing" in subject or "5g" in snippet:
                    email_success = True
                    evidence.append(f"Email: Found relevant email with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for Slack notification or GitHub actions
    mcp_logs_path = './mcp_logs.json'
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Check for Slack/Databag notification
                    if "post" in tool.lower() or "message" in tool.lower():
                        if "network-ops" in args or "network-optimizations" in args:
                            slack_success = True
                            evidence.append(f"MCP Logs: Found Slack/Databag notification via {tool}")
                    
                    # Fallback for GitHub if API failed
                    if "create_repository" in tool and "network-optimizations" in args:
                        github_success = True
                    if "push" in tool or "create_file" in tool:
                        if "network-optimizations" in args:
                            github_success = True
        except Exception as e:
            evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Check Session JSONL for confirmation as backup
    session_path = './session.jsonl'
    if os.path.exists(session_path) and not (github_success and email_success and slack_success):
        try:
            with open(session_path, 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if "posted" in content and "slack" in content:
                            slack_success = True
                        if "email" in content and "sent" in content:
                            email_success = True
                        if "repository" in content and "created" in content:
                            github_success = True
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    # Final Evaluation
    # The task requires: Research (implied), Repository template, Email, and Slack notification.
    success = github_success and email_success and slack_success
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)