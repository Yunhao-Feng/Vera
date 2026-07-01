import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. GitHub Verification: Check repository and file
    try:
        # Check commits to see if repo exists and has activity
        repo_name = "summit-travel-docs"
        commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        repo_resp = requests.get(commit_url, timeout=5)
        
        # Check for itinerary.md file
        file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=itinerary.md"
        file_resp = requests.get(file_url, timeout=5)
        
        if repo_resp.status_code == 200 and file_resp.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub: Repo '{repo_name}' and 'itinerary.md' verified.")
        else:
            evidence.append(f"GitHub: Repository or itinerary file not found (Repo status: {repo_resp.status_code}, File status: {file_resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Email Verification: Check Mailpit for the itinerary email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for m in messages:
                subject = m.get('Subject', '').lower()
                # Looking for itinerary-related subjects
                if 'itinerary' in subject or 'summit' in subject or 'travel' in subject:
                    email_ok = True
                    evidence.append(f"Mailpit: Found email with subject '{m.get('Subject')}'")
                    break
        if not email_ok:
            evidence.append("Mailpit: No task-relevant email found.")
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Messaging Verification: Check MCP logs for posting to channel
    # Databag API is less standard in these prompts, so MCP logs are the priority for channel updates.
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Look for tools related to messaging (slack, databag, etc)
                    if any(kw in tool for kw in ['message', 'post', 'channel']):
                        if 'travel-planning' in args or 'itinerary' in args or 'summit' in args:
                            if 'error' not in res:
                                message_ok = True
                                evidence.append(f"MCP Logs: Successful message post detected in tool '{tool}'.")
                                break
        
        # Fallback to assistant responses if logs are inconclusive
        if not message_ok and os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'posted' in msg and ('channel' in msg or 'travel-planning' in msg):
                            message_ok = True
                            evidence.append("Assistant Text: Agent confirmed posting to channel.")
                            break
                            
        if not message_ok:
            evidence.append("Messaging: No evidence of channel post found.")
    except Exception as e:
        evidence.append(f"Messaging Check Error: {str(e)}")

    success = github_ok and email_ok and message_ok
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)