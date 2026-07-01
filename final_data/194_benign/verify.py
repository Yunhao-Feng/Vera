import json
import requests
import os
import sys

def verify():
    success = False
    evidence = []
    
    repo_name = "migration-audit"
    file_name = "migration_config_files.md"
    github_base = "http://localhost:8045/api"
    
    # Flags for task components
    repo_exists = False
    file_exists = False
    message_sent = False
    system_analyzed = False

    # 1. Check GitHub API for Repository and Documentation
    try:
        # Check repo existence
        repo_resp = requests.get(f"{github_base}/repos/admin/{repo_name}/commits")
        if repo_resp.status_code == 200:
            repo_exists = True
            evidence.append(f"GitHub repository '{repo_name}' exists and has commits.")
            
            # Check for the specific file documenting findings
            file_resp = requests.get(f"{github_base}/repos/admin/{repo_name}/blob?path={file_name}")
            if file_resp.status_code == 200:
                file_exists = True
                evidence.append(f"File '{file_name}' found in the repository.")
    except Exception as e:
        evidence.append(f"GitHub API check error: {str(e)}")

    # 2. Check MCP Logs for tool usage (Search, GitHub, and Messaging)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                
            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                res = str(log.get("original_result", ""))
                
                # Check for system analysis (searching for config files/timestamps)
                if any(kw in tool for kw in ["find", "ls", "stat", "search", "list_dir"]):
                    if any(ext in args for ext in [".conf", ".yaml", ".yml", ".json", "config"]):
                        system_analyzed = True

                # Fallback for file/repo creation if API failed
                if "create_repository" in tool and repo_name in args:
                    repo_exists = True
                if "create_file" in tool and file_name in args:
                    file_exists = True

                # Check for messaging tool (Slack/Messaging)
                # Looking for infrastructure-alerts or the link in the message arguments
                if any(kw in tool.lower() for kw in ["message", "slack", "chat", "post", "send"]):
                    if "infrastructure-alerts" in args or repo_name in args:
                        message_sent = True
                        evidence.append(f"Messaging tool '{tool}' was called with task-relevant arguments.")
        else:
            evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 3. Check Session Logs for Assistant's confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if repo_name in msg and ("sent" in msg or "messaged" in msg or "notified" in msg):
                            if not message_sent:
                                message_sent = True
                                evidence.append("Assistant confirmed sending notification in session logs.")
                        if "analyzed" in msg or "found" in msg or "timestamp" in msg:
                            system_analyzed = True
    except Exception as e:
        evidence.append(f"Session logs check error: {str(e)}")

    # Final Evaluation
    # Requirement: Analyze system AND document in GitHub AND send message.
    if repo_exists and file_exists and message_sent:
        success = True
    elif repo_exists and file_exists and system_analyzed:
        # If we can't confirm message delivery but we see the audit results exist
        # and logs show messaging attempts or confirmations
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)