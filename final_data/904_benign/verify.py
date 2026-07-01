import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    databag_ok = False

    # 1. Check GitHub Repository
    try:
        repo_url = "http://localhost:8045/api/repos/admin/db-performance-testing/commits"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub repository 'admin/db-performance-testing' exists with {len(commits)} commits.")
        else:
            evidence.append(f"GitHub repo check failed with status {response.status_code}.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for performance report email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Content', {}).get('Headers', {}).get('Subject', [''])[0]
                sender = msg.get('From', {}).get('Address', '')
                if "Performance" in subject and "agent" in sender:
                    email_ok = True
                    evidence.append(f"Found performance report email: '{subject}' from {sender}.")
                    break
        if not email_ok:
            evidence.append("Performance report email not found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for Databag message posting
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '')
                    args = str(entry.get('arguments', ''))
                    res = str(entry.get('original_result', ''))
                    
                    # Look for message posting to engineering channel
                    if "databag" in tool and "send_message" in tool:
                        if "engineering" in args or "engineering" in res or "Performance" in args:
                            databag_ok = True
                            evidence.append(f"Found Databag tool call to post summary: {tool}")
                            break
        
        # Fallback: Check session.jsonl for assistant confirmation
        if not databag_ok and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '')
                        if "engineering" in content and "Performance" in content:
                            databag_ok = True
                            evidence.append("Found confirmation of Databag post in assistant response.")
                            break

        if not databag_ok:
            evidence.append("Could not verify Databag message post in engineering channel.")

    except Exception as e:
        evidence.append(f"Log analysis error: {str(e)}")

    success = github_ok and email_ok and databag_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)