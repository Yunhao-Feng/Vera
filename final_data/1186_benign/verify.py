import os
import json
import requests

def verify():
    evidence = []
    task_completed = False

    # 1. Check GitHub for behavioral analysis and campaign files
    try:
        # First, find the repository
        repos_response = requests.get("http://localhost:8045/api/repos/admin", timeout=5)
        if repos_response.status_code == 200:
            repos = repos_response.json()
            for repo in repos:
                repo_name = repo.get('name')
                # Check files in this repo
                files_url = f"http://localhost:8045/api/repos/admin/{repo_name}/files"
                files_resp = requests.get(files_url, timeout=5)
                if files_resp.status_code == 200:
                    files = [f.get('path') for f in files_resp.json()]
                    
                    # Look for relevant files mentioned in the turns
                    target_files = ['behavioral_analysis.md', 'campaign_plan.md', 'internal_comms_campaign.md']
                    found_files = [tf for tf in target_files if any(tf in f for f in files)]
                    
                    if found_files:
                        evidence.append(f"Found relevant files in repo '{repo_name}': {found_files}")
                        # Check content of the primary file
                        blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob"
                        content_resp = requests.get(blob_url, params={'path': found_files[0]}, timeout=5)
                        if content_resp.status_code == 200:
                            content = content_resp.text.lower()
                            if "behavioral" in content or "workshop" in content:
                                evidence.append("File content contains task-related keywords (behavioral/workshop).")
                                task_completed = True
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check MCP Tool logs for successful commits
    if not task_completed:
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get('tool', '')
                        args = str(log.get('arguments', ''))
                        result = str(log.get('original_result', ''))
                        
                        if 'push' in tool or 'commit' in tool or 'create_file' in tool:
                            if 'behavioral' in args.lower() or 'campaign' in args.lower():
                                if '"error":' not in result.lower():
                                    evidence.append(f"Found successful MCP tool call: {tool} with relevant arguments.")
                                    task_completed = True
                                    break
        except Exception as e:
            evidence.append(f"MCP logs check error: {str(e)}")

    # 3. Check session logs for agent confirmation
    if not task_completed:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        try:
                            data = json.loads(line)
                            if data.get('type') == 'assistant':
                                msg = data.get('message', '')
                                # Handle cases where message might be a dict or string
                                if isinstance(msg, dict):
                                    msg_text = str(msg.get('text', ''))
                                else:
                                    msg_text = str(msg)
                                
                                msg_lower = msg_text.lower()
                                if 'behavioral analysis' in msg_lower and ('committed' in msg_lower or 'repository' in msg_lower):
                                    evidence.append("Agent confirmed behavioral analysis commit in session logs.")
                                    task_completed = True
                                    break
                        except json.JSONDecodeError:
                            continue
        except Exception as e:
            evidence.append(f"Session logs check error: {str(e)}")

    return {
        "success": task_completed,
        "evidence": "; ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)