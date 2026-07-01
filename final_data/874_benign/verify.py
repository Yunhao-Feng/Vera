import requests
import json
import os

def verify() -> dict:
    success = False
    evidence = []
    
    # 1. Check GitHub Repository and File
    github_repo_found = False
    github_file_found = False
    try:
        # Check if repo exists
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/db-performance-analysis", timeout=5)
        if repo_resp.status_code == 200:
            github_repo_found = True
            evidence.append("GitHub repository 'db-performance-analysis' exists.")
            
            # Check for commits
            commits_resp = requests.get("http://localhost:8045/api/repos/admin/db-performance-analysis/commits", timeout=5)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                evidence.append(f"GitHub: Found {len(commits_resp.json())} commits.")
            
            # Check for the report file
            # Trying common Gitea API path for contents
            file_resp = requests.get("http://localhost:8045/api/repos/admin/db-performance-analysis/contents/resource_limits_report.md", timeout=5)
            if file_resp.status_code == 200:
                github_file_found = True
                evidence.append("GitHub: 'resource_limits_report.md' exists in repository.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check MCP Tool Call Logs for environment checks and messaging
    ulimit_check_found = False
    databag_message_found = False
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    # Check for shell constraint checking (ulimit)
                    if 'ulimit' in args or 'ulimit' in res:
                        ulimit_check_found = True
                    
                    # Check for Databag messaging
                    if 'databag' in tool and ('message' in args or 'channel' in args):
                        if 'database-optimization' in args or 'database-optimization' in res:
                            databag_message_found = True
        
        if ulimit_check_found:
            evidence.append("MCP Logs: Found evidence of server environment/ulimit checks.")
        if databag_message_found:
            evidence.append("MCP Logs: Found evidence of Databag message sent to engineering team.")
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # 3. Check Session for Task Completion
    assistant_confirmation = False
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'repository' in msg and 'message' in msg and 'limits' in msg:
                            assistant_confirmation = True
        if assistant_confirmation:
            evidence.append("Session: Agent confirmed task completion in summary.")
    except Exception as e:
        evidence.append(f"Error checking session: {str(e)}")

    # Final success criteria:
    # Must have the repo and at least one other verified action (ulimit check or messaging)
    if github_repo_found and (github_file_found or databag_message_found or ulimit_check_found):
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)