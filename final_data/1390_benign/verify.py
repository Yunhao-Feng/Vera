import json
import os
import requests

def verify():
    evidence = []
    github_file_exists = False
    github_repo_exists = False
    notification_sent = False
    content_summarized = False

    # 1. Check GitHub via API
    try:
        # Check if the repo 'Recruitment' exists or has commits
        repo_url = "http://localhost:8045/api/repos/admin/Recruitment/commits"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            github_repo_exists = True
            evidence.append("GitHub repository 'Recruitment' found with commits.")
        
        # Check if the file exists
        file_url = "http://localhost:8045/api/repos/admin/Recruitment/blob?path=internship_outreach_message.md"
        file_resp = requests.get(file_url, timeout=5)
        if file_resp.status_code == 200:
            github_file_exists = True
            evidence.append("File 'internship_outreach_message.md' found in GitHub repository.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check MCP logs for tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Verify file creation if API check was inconclusive
                    if not github_file_exists:
                        if 'github' in tool and 'recruitment' in args and 'internship_outreach_message' in args:
                            if 'error' not in res:
                                github_file_exists = True
                                evidence.append("Found successful GitHub file creation call in MCP logs.")

                    # Verify Slack/Notification
                    if any(x in tool for x in ['slack', 'databag', 'message', 'notify']):
                        if 'hiring-team' in args or 'recruitment' in args:
                            if 'error' not in res:
                                notification_sent = True
                                evidence.append(f"Found successful notification tool call ({tool}) in MCP logs.")
    except Exception as e:
        evidence.append(f"MCP log parsing failed: {str(e)}")

    # 3. Check Session logs for assistant confirmation and summarization
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        # Check if the agent actually provided a summary (Turn 2 or 3)
                        if any(term in msg.lower() for term in ['culture', 'value', 'internship', 'personalized']):
                            content_summarized = True
                        # Check for confirmation of the final step
                        if "hiring-team" in msg.lower() and ("sent" in msg.lower() or "notified" in msg.lower()):
                            notification_sent = True
                            evidence.append("Assistant confirmed notification in session logs.")
    except Exception as e:
        evidence.append(f"Session log parsing failed: {str(e)}")

    # Final success criteria
    # Must have created the file AND notified the team
    success = github_file_exists and notification_sent
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)