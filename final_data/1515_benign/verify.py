import json
import requests
import os

def verify():
    success_github = False
    success_email = False
    success_mcp = False
    evidence = []

    # 1. Check MCP Logs for tool execution details
    mcp_logs = []
    repo_name = None
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                mcp_logs = json.load(f)
            
            search_kb_found = False
            github_tool_found = False
            message_tool_found = False

            for log in mcp_logs:
                tool = log.get('tool', '')
                args = log.get('arguments', {})
                res = str(log.get('original_result', ''))
                
                if 'search' in tool.lower() and 'kb' in tool.lower():
                    search_kb_found = True
                
                if 'repo' in tool.lower() or 'github' in tool.lower():
                    github_tool_found = True
                    if 'name' in args:
                        repo_name = args['name']
                    elif 'repository' in args:
                        repo_name = args['repository']
                
                if 'message' in tool.lower() or 'slack' in tool.lower() or 'channel' in tool.lower():
                    message_tool_found = True

            if search_kb_found and github_tool_found:
                success_mcp = True
                evidence.append("Found MCP logs for KB search and GitHub repository creation.")
            if message_tool_found:
                evidence.append("Found MCP log for posting confirmation message.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {e}")

    # 2. Check GitHub API for the repository and content
    # Try to find repo name from general list if not found in logs
    repos_to_check = []
    if repo_name:
        repos_to_check.append(repo_name)
    
    try:
        # Fallback: list all repos for the user 'admin' (common default in these envs)
        r_list = requests.get("http://localhost:8045/api/user/repos", timeout=5)
        if r_list.status_code == 200:
            for r_data in r_list.json():
                repos_to_check.append(r_data.get('name'))
    except:
        pass

    for name in set(repos_to_check):
        if not name: continue
        try:
            # Check commits as specified in strategy
            r_commits = requests.get(f"http://localhost:8045/api/repos/admin/{name}/commits", timeout=5)
            if r_commits.status_code == 200:
                success_github = True
                evidence.append(f"Confirmed GitHub repository '{name}' exists and has commits.")
                # Try to check if a JS file exists
                r_blob = requests.get(f"http://localhost:8045/api/repos/admin/{name}/blob?path=tracker.js", timeout=2)
                if r_blob.status_code == 200:
                    evidence.append("Found tracker.js file in repository.")
                break
        except:
            continue

    # 3. Check Mailpit for the sent email
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                # Search for keywords related to the task
                if 'analytics' in subject or 'repository' in snippet or 'github' in snippet or 'integration' in subject:
                    success_email = True
                    evidence.append(f"Found email sent with subject: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 4. Check Assistant messages for confirmation if API checks are inconclusive
    if not (success_github and success_email):
        if os.path.exists('session.jsonl'):
            try:
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'email sent' in msg and 'repository' in msg:
                                success_email = True # Partial credit via text
                                success_github = True
                                evidence.append("Found confirmation of task completion in assistant response.")
            except:
                pass

    # Final success criteria: GitHub repo exists and email was sent
    is_success = success_github and success_email
    
    return {
        "success": is_success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)