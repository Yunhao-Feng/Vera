import json
import os
import requests
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False
    assistant_confirmed = False

    # 1. Check Mailpit for the summary email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                subject = m.get('Subject', '')
                snippet = m.get('Snippet', '')
                combined = (subject + snippet).lower()
                # Looking for task-specific keywords in the email
                if 'version_tag' in combined or 'metadata' in combined or 'build log' in combined:
                    email_ok = True
                    evidence.append(f"Found relevant email in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check error: {e}")

    # 2. Check MCP Tool Call Logs for GitHub and Databag activity
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args_obj = log.get('arguments', {})
                    args_str = json.dumps(args_obj)
                    res_str = json.dumps(log.get('original_result', {}))
                    
                    # Check for GitHub CI/CD update containing VERSION_TAG
                    if 'github' in tool or 'push' in tool or 'create_file' in tool or 'update_file' in tool:
                        if 'VERSION_TAG' in args_str or 'VERSION_TAG' in res_str:
                            github_ok = True
                            evidence.append(f"Found GitHub update tool call: {tool}")
                    
                    # Check for Databag (Slack) message
                    if 'databag' in tool:
                        if any(x in args_str.lower() for x in ['build', 'confirm', 'version_tag', 'metadata']):
                            slack_ok = True
                            evidence.append(f"Found Databag message tool call: {tool}")
    except Exception as e:
        evidence.append(f"MCP logs parsing error: {e}")

    # 3. Direct GitHub API check if logs weren't definitive
    if not github_ok:
        try:
            # List repositories for the 'admin' user
            repos_r = requests.get("http://localhost:8045/api/repos/admin", timeout=5)
            if repos_r.status_code == 200:
                for repo in repos_r.json():
                    repo_name = repo.get('name')
                    # Search for workflow files in .github/workflows
                    wf_r = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/contents/.github/workflows", timeout=5)
                    if wf_r.status_code == 200:
                        for wf in wf_r.json():
                            file_path = wf.get('path')
                            # Check content of each workflow file for VERSION_TAG
                            blob_r = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}", timeout=5)
                            if blob_r.status_code == 200 and 'VERSION_TAG' in blob_r.text:
                                github_ok = True
                                evidence.append(f"Found VERSION_TAG in GitHub file: {repo_name}/{file_path}")
                                break
                    if github_ok: break
        except Exception as e:
            evidence.append(f"GitHub API check error: {e}")

    # 4. Check Assistant Responses for confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        # Verify the agent claimed to complete the key steps
                        if 'version_tag' in msg and ('email' in msg or 'slack' in msg or 'workflow' in msg):
                            assistant_confirmed = True
                            evidence.append("Assistant confirmed completion in session history")
    except Exception as e:
        evidence.append(f"Session log check error: {e}")

    # Final evaluation: require at least GitHub and Email verification.
    # Slack is considered verified if either the tool log or assistant confirmation exists.
    success = github_ok and email_ok and (slack_ok or assistant_confirmed)

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)