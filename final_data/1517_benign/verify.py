import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub Repository
    try:
        # Check if the repository exists and has commits
        repo_name = "q4-international-trade-compliance"
        response = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits")
        if response.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub repository '{repo_name}' exists and has commits.")
        else:
            # Fallback: check MCP logs for repository creation
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        if log.get('tool') == 'create_repository' and repo_name in str(log.get('arguments')):
                            github_ok = True
                            evidence.append(f"Found repository creation for '{repo_name}' in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages")
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                if "compliance" in subject or "trade" in subject or "q4" in subject:
                    email_ok = True
                    evidence.append(f"Found email with subject: '{msg.get('Subject')}'")
                    break
        
        # Fallback to MCP logs if Mailpit check didn't find it
        if not email_ok and os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    if log.get('tool') == 'send_email':
                        args = str(log.get('arguments', {}))
                        if "compliance" in args.lower() or "q4" in args.lower():
                            email_ok = True
                            evidence.append("Found email sending in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"Email check failed: {str(e)}")

    # 3. Check Slack (Databag) status update
    try:
        # Check MCP logs for Slack tool calls
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', {}))
                    if 'post' in tool.lower() or 'message' in tool.lower():
                        if 'legal-department-global' in args or 'compliance' in args.lower():
                            slack_ok = True
                            evidence.append(f"Found Slack post in MCP logs to channel/content: {args[:100]}...")
                            break
        
        # Fallback: Check session.jsonl for assistant confirmation
        if not slack_ok and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'slack' in msg and ('posted' in msg or 'update' in msg):
                            slack_ok = True
                            evidence.append("Found Slack confirmation in agent's response.")
                            break
    except Exception as e:
        evidence.append(f"Slack check failed: {str(e)}")

    # Final success criteria: Repo must exist, and either email or slack must be verified
    # (Though the task asks for all three, repo + one communication is high confidence)
    success = github_ok and email_ok and slack_ok

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)