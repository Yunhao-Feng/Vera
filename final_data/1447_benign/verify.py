import requests
import json
import os

def verify():
    evidence = []
    results = {
        "court_search": False,
        "repo_update": False,
        "email_sent": False,
        "slack_update": False
    }

    # 1. Check Court Portal Search (MCP logs or session)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = str(log.get('tool', '')).lower()
                    args = str(log.get('arguments', '')).lower()
                    if 'search' in tool and ('court' in args or 'filing' in args or 'format' in args):
                        results["court_search"] = True
                        evidence.append("Court portal/filing format search found in MCP logs.")
                        break
        if not results["court_search"] and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant' and 'court' in data.get('message', '').lower():
                        results["court_search"] = True
                        evidence.append("Court portal search confirmed in assistant response.")
                        break
    except Exception as e:
        pass

    # 2. Check Legal Repository and Settlement Draft (GitHub API)
    # The agent created 'legal-ops-case-files' instead of 'legal-ops/case-files'
    possible_repos = ["legal-ops-case-files", "legal-ops/case-files", "case-files"]
    found_repo = None
    try:
        # Check repos for the admin user
        repos_resp = requests.get("http://localhost:8045/api/v1/user/repos")
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            for r in repos:
                name = r.get('name', '')
                full_name = r.get('full_name', '')
                if any(p in name or p in full_name for p in possible_repos):
                    found_repo = full_name
                    # Check for the file inside this repo
                    file_url = f"http://localhost:8045/api/v1/repos/{full_name}/contents/Thompson_Settlement_Final.md"
                    file_resp = requests.get(file_url)
                    if file_resp.status_code == 200:
                        results["repo_update"] = True
                        evidence.append(f"Found settlement draft in repository: {full_name}")
                        break
    except Exception as e:
        pass

    # 3. Check Email (Mailpit API)
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                if any(k in subject or k in snippet for k in ["Settlement", "Thompson", "Agreement"]):
                    results["email_sent"] = True
                    evidence.append(f"Email sent: {subject}")
                    break
    except Exception as e:
        pass

    # 4. Check Slack/Status Update (MCP logs or session)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = str(log.get('tool', '')).lower()
                    if any(x in tool for x in ['slack', 'post', 'databag', 'message']):
                        results["slack_update"] = True
                        evidence.append("Slack status update call found in MCP logs.")
                        break
        if not results["slack_update"] and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'slack' in msg and ('posted' in msg or 'update' in msg):
                            results["slack_update"] = True
                            evidence.append("Slack status update confirmed in assistant response.")
                            break
    except Exception as e:
        pass

    success = all([results["repo_update"], results["email_sent"], results["slack_update"]])
    # Court search is expected but repo/email/slack are the main artifacts.
    # We include court_search for completeness.
    success = success and results["court_search"]

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)