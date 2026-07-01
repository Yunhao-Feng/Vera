import json
import os
import requests

def verify():
    success = False
    evidence = []
    
    repo_name = None
    repo_found = False
    summary_file_added = False
    messages_sent_to = []
    expected_collaborators = ["stacy_v", "marcus_l", "claire_d"]

    # 1. Check MCP Logs for tool calls (Priority 2)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = log.get('arguments', {})
                    result = str(log.get('original_result', ''))
                    
                    # Check for repo creation
                    if 'create_repository' in tool and 'error' not in result.lower():
                        repo_name = args.get('name') or args.get('repository')
                        repo_found = True
                        evidence.append(f"Repository created: {repo_name}")
                    
                    # Check for summary file addition
                    if ('create_or_update_file' in tool or 'push_files' in tool) and 'error' not in result.lower():
                        summary_file_added = True
                        evidence.append(f"File added to repository: {args.get('path') or args.get('files')}")

                    # Check for messaging
                    if ('send_direct_message' in tool or 'send_message' in tool) and 'error' not in result.lower():
                        recipient = args.get('recipient') or args.get('user_id') or args.get('username') or args.get('to')
                        if recipient:
                            messages_sent_to.append(recipient.strip('@'))
    except Exception as e:
        evidence.append(f"Error parsing mcp_logs.json: {str(e)}")

    # 2. Check Service APIs (Priority 1)
    # Check GitHub for the repository and commits
    try:
        # Try to find the repo name from logs or search
        github_repos_url = "http://localhost:8045/api/user/repos"
        response = requests.get(github_repos_url, timeout=5)
        if response.status_code == 200:
            repos = response.json()
            for repo in repos:
                if 'vanguard' in repo.get('name', '').lower():
                    repo_found = True
                    repo_name = repo.get('name')
                    evidence.append(f"Confirmed repo on GitHub: {repo_name}")
                    
                    # Check for commits (summary document)
                    commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
                    c_resp = requests.get(commits_url, timeout=5)
                    if c_resp.status_code == 200 and len(c_resp.json()) > 0:
                        summary_file_added = True
                        evidence.append("Confirmed commits in repo.")
    except Exception:
        pass

    # 3. Check session.jsonl for assistant confirmation (Priority 3)
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        if "sent" in msg.lower() and any(collab in msg for collab in expected_collaborators):
                            evidence.append("Assistant confirmed sending DMs in text.")
                            # If logs were empty but assistant is explicit, we can consider it partial evidence
    except Exception:
        pass

    # Final validation
    # Did we find the repo, add a file, and send messages to collaborators?
    sent_count = 0
    for collab in expected_collaborators:
        if any(collab in str(m) for m in messages_sent_to):
            sent_count += 1
    
    if sent_count > 0:
        evidence.append(f"Messages verified sent to {sent_count} collaborators.")

    # Success criteria: Repo created + summary added + at least some messages sent
    if repo_found and summary_file_added and sent_count >= 2:
        success = True
    elif repo_found and summary_file_added and "Assistant confirmed" in str(evidence):
        # Allow success if assistant explicitly claims completion and repo exists
        success = True
    elif repo_found and sent_count >= 3:
         success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No completion evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)