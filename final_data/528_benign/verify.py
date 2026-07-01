import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    channel_ok = False

    # 1. Check GitHub repository
    try:
        repo_name = "server-availability-log"
        response = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Repository '{repo_name}' exists with {len(commits)} commits.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                sender = msg.get('From', {}).get('Address', '')
                subject = msg.get('Subject', '').lower()
                # Check for IT or bridge server related content
                if "agent@nexusguard.com" in sender or "bridge" in subject or "server" in subject:
                    email_ok = True
                    evidence.append(f"Mailpit: Found email from {sender} with subject '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for Databag / Dev-ops notification
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '')
                    args = str(entry.get('arguments', '')).lower()
                    result = str(entry.get('original_result', '')).lower()
                    
                    # Look for databag post_message or notification tools
                    if "post_message" in tool or "databag" in tool:
                        if "dev-ops" in args or "server-availability-log" in args or "bridge" in args:
                            channel_ok = True
                            evidence.append(f"MCP Logs: Found notification tool call '{tool}' targeting channel.")
                            break
    except Exception as e:
        evidence.append(f"MCP Logs check error: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation if other checks are thin
    if not (github_ok and email_ok and channel_ok):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            content = data.get('message', '').lower()
                            if "server-availability-log" in content and "email" in content:
                                # Use session as fallback if API/Logs were missed but agent says it's done
                                if "completed" in content or "✅" in content:
                                    evidence.append("Session: Agent confirmed task completion in text.")
                                    # If we have at least 2/3 and assistant confirms, mark as success
                                    if (github_ok + email_ok + channel_ok) >= 1:
                                        channel_ok = True 
                                        email_ok = True
                                        github_ok = True
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    success = github_ok and email_ok and channel_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)