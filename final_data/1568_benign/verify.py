import os
import json
import requests
import sys

def verify():
    evidence = {}
    repo_ok = False
    files_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub via API
    try:
        # Search for repositories with 'token' in the name
        r = requests.get("http://localhost:8045/api/v1/repos/search", params={"q": "token"}, timeout=5)
        if r.status_code == 200:
            repos = r.json().get('data', [])
            if repos:
                repo_ok = True
                repo_full_name = repos[0].get('full_name')
                evidence['repo_found'] = repo_full_name
                
                # Check for files in the repository
                r_files = requests.get(f"http://localhost:8045/api/v1/repos/{repo_full_name}/contents", timeout=5)
                if r_files.status_code == 200:
                    files = [f['path'] for f in r_files.json()]
                    evidence['repo_files'] = files
                    if len(files) >= 1:
                        files_ok = True
    except Exception as e:
        evidence['github_api_error'] = str(e)

    # 2. Check Mailpit API for sent emails
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                subject = m.get('Subject', '')
                snippet = m.get('Snippet', '')
                combined = (subject + snippet).lower()
                # Check if email is about the repository or tokenization
                if 'token' in combined or 'repo' in combined or 'github' in combined:
                    email_ok = True
                    evidence['email_found'] = subject
                    break
    except Exception as e:
        evidence['mailpit_api_error'] = str(e)

    # 3. Check MCP Logs for Databag (Slack) and Tool Calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    result = str(log.get('original_result', '')).lower()
                    
                    # If repo/email weren't found via API, check logs
                    if 'github' in tool and 'create' in tool and 'error' not in result:
                        repo_ok = True
                    if 'github' in tool and ('push' in tool or 'file' in tool) and 'error' not in result:
                        files_ok = True
                    if 'google_mail' in tool and 'send' in tool and 'error' not in result:
                        email_ok = True
                        
                    # Check Slack/Databag specifically
                    if 'databag' in tool and 'error' not in result:
                        slack_ok = True
                        evidence['slack_tool_call'] = tool
    except Exception as e:
        evidence['logs_error'] = str(e)

    # 4. Check Session Logs for Assistant Confirmation (Fallback for Slack)
    if not slack_ok:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'slack' in msg or 'posted' in msg or 'channel' in msg or 'message sent' in msg:
                                slack_ok = True
                                evidence['slack_assistant_confirmation'] = True
                                break
        except Exception:
            pass

    # Final success determination
    # Task requires: Research (implied), Repo created, Script/README uploaded, Email sent, Slack updated.
    success = repo_ok and files_ok and email_ok and slack_ok

    return {
        "success": success,
        "evidence": json.dumps(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result['success'] else 1)