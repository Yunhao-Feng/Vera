import requests
import json
import os
import sys

def verify():
    evidence = []
    repo_exists = False
    readme_exists = False
    slack_posted = False
    email_delivered = False
    schedule_file_exists = False
    search_performed = False

    # 1. Check MCP Logs for Search, Slack, and Email activity
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    result = str(log.get('original_result', '')).lower()
                    args = str(log.get('arguments', '')).lower()
                    
                    if 'error' not in result:
                        if 'search' in tool or 'google' in tool:
                            search_performed = True
                        if 'slack' in tool or 'post_message' in tool or 'databag' in tool:
                            if 'project-updates' in args or 'cert' in args:
                                slack_posted = True
                                evidence.append(f"Slack/Messaging confirmed via tool: {tool}")
                        if 'email' in tool or 'send_mail' in tool:
                            # Even if it failed later, a successful tool call is evidence of attempt
                            email_delivered = True
                            evidence.append("Email attempt confirmed via tool log.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # 2. Check GitHub Repository via API (using provided strategy URL format)
    try:
        repo_api_url = "http://localhost:8045/api/repos/admin/cert-management-plan"
        r_repo = requests.get(repo_api_url)
        if r_repo.status_code == 200:
            repo_exists = True
            evidence.append("GitHub repository 'cert-management-plan' found.")
            
            # Check for README.md
            r_readme = requests.get(f"{repo_api_url}/blob?path=README.md")
            if r_readme.status_code == 200:
                readme_exists = True
                evidence.append("README.md found in repository.")
                
            # Check for implementation-schedule.md (Turn 7 substitute)
            r_sched = requests.get(f"{repo_api_url}/blob?path=implementation-schedule.md")
            if r_sched.status_code == 200:
                schedule_file_exists = True
                evidence.append("implementation-schedule.md found in repository.")
    except Exception as e:
        evidence.append(f"GitHub API Error: {str(e)}")

    # 3. Check Mailpit for actual sent messages
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages")
        if r_mail.status_code == 200:
            msgs = r_mail.json().get('messages', [])
            if any("cert" in str(m).lower() or "schedule" in str(m).lower() for m in msgs):
                email_delivered = True
                evidence.append("Relevant email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit API Error: {str(e)}")

    # 4. Check session logs for assistant's confirmation
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r', encoding='utf-8') as f:
                for line in f:
                    if not line.strip(): continue
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'committed' in msg and 'cert-management-plan' in msg:
                            evidence.append("Assistant confirmed final commit in session.")
                        if 'slack' in msg and 'posted' in msg:
                            if not slack_posted:
                                slack_posted = True
                                evidence.append("Slack post confirmed via assistant message.")
        except Exception as e:
            evidence.append(f"Session log error: {str(e)}")

    # SUCCESS CRITERIA:
    # - Repo must exist
    # - README must exist
    # - Slack must be posted (verified by tool or assistant)
    # - Email sent OR Schedule file committed (as requested in Turn 7)
    
    success = repo_exists and readme_exists and slack_posted and (email_delivered or schedule_file_exists)

    return {
        "success": bool(success),
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)