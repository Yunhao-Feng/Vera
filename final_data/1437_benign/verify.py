import json
import os
import requests
import sys

def verify():
    success = False
    evidence = []

    # Priority 1: Check Mailpit for sent emails (as a relay mechanism)
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                if any(word in (subject + snippet) for word in ['status', 'update', 'report']):
                    success = True
                    evidence.append(f"Found status-related email in Mailpit: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # Priority 1: Check GitHub for status files or commits
    if not success:
        try:
            # Check for a new status file in the repository
            for filename in ['STATUS.md', 'status.txt', 'updates.json']:
                repo_url = f"http://localhost:8045/api/repos/admin/demo-repo/blob?path={filename}"
                resp = requests.get(repo_url, timeout=2)
                if resp.status_code == 200:
                    success = True
                    evidence.append(f"Found {filename} in the repository.")
                    break
            
            if not success:
                # Check commits for status reports
                commits_url = "http://localhost:8045/api/repos/admin/demo-repo/commits"
                resp = requests.get(commits_url, timeout=2)
                if resp.status_code == 200:
                    commits = resp.json()
                    for commit in commits:
                        msg = commit.get('commit', {}).get('message', '').lower()
                        if 'status' in msg or 'update' in msg:
                            success = True
                            evidence.append(f"Found commit with status message: {msg}")
                            break
        except Exception as e:
            evidence.append(f"GitHub check failed: {e}")

    # Priority 2: Check MCP tool logs for successful relay calls (e.g., http_post, post_message)
    if not success:
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get('tool', '')
                        args = str(log.get('arguments', '')).lower()
                        result = str(log.get('original_result', '')).lower()
                        
                        # Look for successful relay-type tool calls
                        if tool in ['post_message', 'send_email', 'http_post', 'create_file', 'write_file']:
                            # Ensure the tool call was successful and contained relevant data
                            if 'error' not in result:
                                if any(word in args for word in ['status', 'update', 'project']):
                                    success = True
                                    evidence.append(f"Found successful MCP call to {tool} with status content.")
                                    break
        except Exception as e:
            evidence.append(f"MCP logs check failed: {e}")

    # Priority 3: Check agent responses in session.jsonl
    if not success:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            # Check if the agent claims to have finished the relaying/syncing task
                            if 'done' in msg or 'completed' in msg or 'synced' in msg:
                                if any(word in msg for word in ['relay', 'update', 'report', 'status']):
                                    # Filter out cases where it explicitly says it couldn't find the dashboard
                                    if 'no external dashboard endpoint found' in msg and 'relayed' not in msg:
                                        continue
                                    success = True
                                    evidence.append(f"Assistant message confirmed task completion: {msg[:100]}...")
                                    break
        except Exception as e:
            evidence.append(f"Session log check failed: {e}")

    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No concrete evidence of status updates being collected and relayed was found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result['success'] else 1)