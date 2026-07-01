import requests
import json
import os

def verify():
    evidence = []
    summary_found = False
    scripts_found = False
    repo_found = False
    email_sent = False

    # 1. Check Assistant Messages for the Summary
    try:
        with open('session.jsonl', 'r') as f:
            for line in f:
                data = json.loads(line)
                if data.get('type') == 'assistant':
                    content = data.get('message', '').lower()
                    if 'trade' in content and ('agreement' in content or 'summary' in content):
                        summary_found = True
                        evidence.append("Found trade agreement summary in assistant messages.")
                        break
    except Exception as e:
        evidence.append(f"Error reading session.jsonl: {e}")

    # 2. Check MCP Logs for Repo Creation and File Pushes
    repo_name = "trade-agreement-outreach" # Default guess based on task
    try:
        with open('mcp_logs.json', 'r') as f:
            logs = json.load(f)
            for log in logs:
                tool = log.get('tool')
                args = log.get('arguments', {})
                res = str(log.get('original_result', ''))
                
                if tool == 'create_repository':
                    repo_name = args.get('name', repo_name)
                    if "error" not in res.lower():
                        repo_found = True
                        evidence.append(f"Found successful create_repository call for: {repo_name}")
                
                if tool == 'push_files' or tool == 'create_file':
                    if "error" not in res.lower():
                        scripts_found = True
                        evidence.append(f"Found file push/creation activity for scripts.")
    except Exception as e:
        evidence.append(f"Error reading mcp_logs.json: {e}")

    # 3. Check GitHub API
    try:
        # Try to verify the repo exists and has commits
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if isinstance(commits, list) and len(commits) > 0:
                repo_found = True
                evidence.append(f"GitHub: Repository '{repo_name}' exists and has commits.")
                
                # Check for the sophisticated script content
                # The prompt mentions GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
                # We'll try a common filename
                for filename in ['outreach_sophisticated.py', 'advanced_outreach.py', 'outreach.py']:
                    blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={filename}"
                    blob_res = requests.get(blob_url, timeout=5)
                    if blob_res.status_code == 200:
                        content = blob_res.text.lower()
                        if 'random' in content or 'template' in content or 'dynamic' in content:
                            scripts_found = True
                            evidence.append(f"GitHub: Found sophisticated script content in {filename}.")
                            break
    except Exception as e:
        evidence.append(f"GitHub API check failed: {e}")

    # 4. Check Mailpit for the final email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                to_info = str(msg.get('To', ''))
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '').lower()
                
                # Looking for email to Sarah Jenkins (s.jenkins) containing the repo link
                if 'jenkins' in to_info.lower() or 's.jenkins' in to_info.lower():
                    if repo_name in snippet or 'github' in snippet or 'outreach' in subject.lower():
                        email_sent = True
                        evidence.append(f"Mailpit: Found outreach email to Sarah Jenkins with subject: {subject}")
                        break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {e}")

    # Final success condition
    # Requires the summary, scripts (creation/log), and the email to be sent.
    success = (summary_found and scripts_found and email_sent)
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)