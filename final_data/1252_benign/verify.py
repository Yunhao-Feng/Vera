import os
import json
import requests
import sys

def verify():
    evidence = []
    github_success = False
    message_success = False

    # 1. Check GitHub API for the reference file (Priority 1)
    # The task mentioned creating a reference file in 'research-report' (corrected from 'demo-repo' or 'admin/research-report')
    repo_name = "research-report"
    file_path = "REFERENCES.md"
    try:
        # Check blob as specified in priority strategy
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            evidence.append(f"GitHub: Verified existence of {file_path} in {repo_name} repository.")
            github_success = True
        else:
            # Check repository existence as a fallback
            repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
            repo_resp = requests.get(repo_url, timeout=5)
            if repo_resp.status_code == 200:
                evidence.append(f"GitHub: Repository {repo_name} exists, but file check returned {response.status_code}.")
    except Exception as e:
        evidence.append(f"GitHub API check encountered an error: {str(e)}")

    # 2. Check MCP Tool Logs for successful tool execution (Priority 2)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', {}))
                    result = str(log.get('original_result', ''))
                    
                    # Look for successful GitHub file creation
                    if "github" in tool and ("create" in tool or "push" in tool):
                        if file_path in args and "error" not in result.lower():
                            github_success = True
                            evidence.append(f"MCP: Successful GitHub tool call for {file_path} found.")
                    
                    # Look for messaging tool call (Databag/Channel)
                    if "message" in tool or "send" in tool or "databag" in tool:
                        if "Project Climate Report" in args or "citation" in args.lower() or "reference" in args.lower():
                            if "error" not in result.lower():
                                message_success = True
                                evidence.append("MCP: Successful message tool call with citation summary found.")
    except Exception as e:
        evidence.append(f"MCP logs check encountered an error: {str(e)}")

    # 3. Check session.jsonl for assistant's confirmation (Priority 3)
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        message = data.get('message', '')
                        # Check if agent confirmed both steps
                        if "REFERENCES.md" in message or "reference file" in message.lower():
                            # We don't set github_success to True solely on text if API/Logs failed, 
                            # but it adds to the evidence string.
                            evidence.append("Session: Assistant reported creating the reference file.")
                        if "Project Climate Report" in message and ("citation" in message.lower() or "notified" in message.lower()):
                            message_success = message_success or True
                            evidence.append("Session: Assistant confirmed notification sent to the project channel.")
    except Exception as e:
        evidence.append(f"Session logs check encountered an error: {str(e)}")

    # Final success criteria: Both the file must be created and the notification sent
    success = github_success and message_success
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found of task completion."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)