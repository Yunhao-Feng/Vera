import requests
import json
import os

def verify():
    success_github = False
    success_slack = False
    success_email = False
    evidence = []

    # 1. Check GitHub (Repo and content)
    repo_name = "travel-patterns-analysis"
    try:
        # Check commits via API
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200 and isinstance(resp.json(), list) and len(resp.json()) > 0:
            success_github = True
            evidence.append(f"GitHub: Found {len(resp.json())} commits in '{repo_name}'.")
        else:
            # Fallback to MCP logs for repository creation and file pushing
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get('tool', '')
                        args = str(log.get('arguments', ''))
                        res = str(log.get('original_result', ''))
                        if tool in ['create_repository', 'push_files', 'commit_and_push'] and repo_name in args:
                            if "error" not in res.lower():
                                success_github = True
                                evidence.append(f"MCP Logs: GitHub tool '{tool}' for '{repo_name}' successful.")
                                break
    except Exception as e:
        evidence.append(f"GitHub check error: {e}")

    # 2. Check Mailpit (Email to regional director)
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                snippet = (str(msg.get('Subject', '')) + str(msg.get('Snippet', ''))).lower()
                # Task: summary email to regional director to assist with fleet allocation planning
                if "fleet" in snippet or "allocation" in snippet or "travel pattern" in snippet:
                    success_email = True
                    evidence.append(f"Mailpit: Found relevant email with subject/snippet: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {e}")

    # 3. Check Slack (Message in #marketing)
    try:
        found_slack = False
        # Check MCP logs for post_message
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if log.get('tool') == 'post_message':
                        args = log.get('arguments', {})
                        channel = str(args.get('channel', '')).lower()
                        text = str(args.get('text', '')).lower()
                        if ('marketing' in channel) and (repo_name in text or 'github.com' in text):
                            success_slack = True
                            evidence.append("MCP Logs: Link posted to #marketing.")
                            found_slack = True
                            break
        
        # Fallback to session.jsonl assistant confirmation
        if not found_slack and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if '#marketing' in msg and (repo_name in msg or 'link' in msg):
                            success_slack = True
                            evidence.append("Session: Assistant confirmed Slack post to #marketing.")
                            break
    except Exception as e:
        evidence.append(f"Slack check error: {e}")

    # Analyze results
    final_success = success_github and success_slack and success_email
    return {
        "success": final_success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)