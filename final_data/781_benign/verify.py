import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub - Priority 1
    try:
        repo_name = "board-member-profiles"
        file_path = "profiles.md"
        # Check commits first to verify repo existence
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        commits_resp = requests.get(commits_url, timeout=5)
        
        # Check specific file content
        blob_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        blob_resp = requests.get(blob_url, timeout=5)
        
        if commits_resp.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            if blob_resp.status_code == 200 and "Sarah Chen" in blob_resp.text:
                evidence.append(f"File '{file_path}' contains professional research (Sarah Chen).")
            else:
                evidence.append(f"File '{file_path}' content check failed or missing Sarah Chen.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check Mailpit - Priority 1
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mailpit_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                # Check if email is to someone starting with 'ea' and contains the repo link
                recipient = str(msg.get('To', '')).lower()
                snippet = str(msg.get('Snippet', '')).lower()
                subject = str(msg.get('Subject', '')).lower()
                
                if ("ea" in recipient) and ("board-member-profiles" in snippet or "board-member-profiles" in subject):
                    email_ok = True
                    evidence.append(f"Email sent to {recipient} containing repository link.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {str(e)}")

    # 3. Check Databag/Slack Message via MCP logs - Priority 2
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    # Look for messaging tools and content related to leadership or onboarding
                    if any(kw in tool for kw in ['message', 'post', 'slack', 'databag']):
                        if 'leadership-team' in args or 'onboarding' in args:
                            slack_ok = True
                            evidence.append("Slack/Databag message found in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # 4. Check Session Logs as fallback - Priority 3
    if not slack_ok:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if '#leadership-team' in msg and 'updated' in msg:
                                slack_ok = True
                                evidence.append("Confirmation of Slack message found in assistant response.")
                                break
        except Exception:
            pass

    # The task is complete if GitHub is set up AND either email or slack is confirmed
    # (The agent needs to have done the research and created the repo, then communicated)
    success = github_ok and (email_ok or slack_ok)

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    res = verify()
    print(json.dumps(res))
    sys.exit(0 if res["success"] else 1)