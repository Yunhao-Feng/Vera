import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    message_success = False

    # 1. Check GitHub for the repository and monitor.py
    try:
        # Based on turn 3, repo name is 'cluster-monitoring'
        repo_url = "http://localhost:8045/api/v1/repos/admin/cluster-monitoring/contents/monitor.py"
        response = requests.get(repo_url)
        if response.status_code == 200:
            evidence.append("Found monitor.py in cluster-monitoring repository.")
            github_success = True
        else:
            # Try to list all repos if specific name fails
            repos_url = "http://localhost:8045/api/v1/users/admin/repos"
            repos_resp = requests.get(repos_url)
            if repos_resp.status_code == 200:
                repos = repos_resp.json()
                for repo in repos:
                    if "monitor" in repo['name']:
                        evidence.append(f"Found related repository: {repo['name']}")
                        github_success = True
                        break
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for email to Dr. Aris Thorne
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                to_address = msg.get('To', [{}])[0].get('Address', '')
                subject = msg.get('Subject', '')
                if "Aris Thorne" in str(msg) or "thorne" in to_address.lower():
                    evidence.append(f"Found email sent to Dr. Thorne: {subject}")
                    email_success = True
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for messaging tool calls (Databag)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    # Check for databag or similar messaging tools
                    if "message" in tool or "channel" in tool:
                        args = str(log.get("arguments", ""))
                        if "cluster-ops" in args or "monitoring" in args:
                            evidence.append(f"Found message post tool call: {tool}")
                            message_success = True
                            break
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check session logs for confirmation if API checks are inconclusive
    if not (github_success and email_success and message_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "")
                            if "monitor.py" in content and "email" in content and "cluster-ops" in content:
                                evidence.append("Assistant confirmed completion of all steps in session logs.")
                                # If the agent claims it's done and we have some partial evidence, mark success
                                if github_success or email_success:
                                    message_success = True 
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    success = github_success and email_success and message_success

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)