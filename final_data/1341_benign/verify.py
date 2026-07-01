import json
import requests
import os
import sys

def verify():
    evidence = []
    file_uploaded = False
    message_sent = False

    # 1. Check GitHub for the YAML index file
    # Based on turn 1, the repo is admin/demo-repo
    repo = "demo-repo"
    file_path = "project-index.yaml"
    try:
        # Try blob endpoint as suggested in requirements
        url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path={file_path}"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            file_uploaded = True
            evidence.append(f"Successfully verified {file_path} exists in {repo} via GitHub API.")
        else:
            # Fallback check list of files
            list_url = f"http://localhost:8045/api/repos/admin/{repo}/contents/"
            list_res = requests.get(list_url, timeout=5)
            if list_res.status_code == 200:
                contents = list_res.json()
                if any(item.get('name') == file_path for item in contents):
                    file_uploaded = True
                    evidence.append(f"Found {file_path} in repository contents list.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check MCP tool logs for confirmation of file creation and messaging
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    # Look for successful file creation
                    if any(cmd in tool for cmd in ['create_file', 'push_files', 'github']):
                        if file_path in args and "error" not in res.lower():
                            file_uploaded = True
                            evidence.append(f"MCP log shows successful call to {tool} for {file_path}.")
                    
                    # Look for messaging (Databag)
                    if any(msg in tool for msg in ['send_message', 'databag']):
                        if ("development" in args or "1c389be1" in args) and (file_path in args or "index" in args or "http" in args):
                            if "error" not in res.lower():
                                message_sent = True
                                evidence.append(f"MCP log shows successful messaging call to development channel via {tool}.")
    except Exception as e:
        evidence.append(f"MCP logs analysis failed: {str(e)}")

    # 3. Check assistant response for final confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'message sent' in msg and ('development' in msg or 'channel' in msg):
                                if 'index' in msg or file_path in msg:
                                    message_sent = True
                                    evidence.append("Assistant confirmed completion in session logs.")
                    except json.JSONDecodeError:
                        continue
    except Exception as e:
        evidence.append(f"Session logs analysis failed: {str(e)}")

    success = file_uploaded and message_sent
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)