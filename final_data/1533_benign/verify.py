import json
import requests
import os

def verify():
    success_criteria = {
        "repo_created": False,
        "email_sent": False,
        "slack_message_posted": False
    }
    evidence = []

    # 1. Check MCP Logs for tool calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '').lower()
                    args = entry.get('arguments', {})
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except:
                            args = {}
                    
                    # Check Repo Creation
                    if 'create_repository' in tool or 'create_repo' in tool:
                        repo_name = args.get('name', '')
                        if repo_name.startswith('re') and repo_name.endswith('24'):
                            success_criteria["repo_created"] = True
                            evidence.append(f"Repo creation found in logs: {repo_name}")
                    
                    # Check Email Sent
                    if 'send_email' in tool:
                        body = str(args.get('body', '')).lower()
                        if 'grand plaza' in body and ('20' in body or 'twenty' in body):
                            success_criteria["email_sent"] = True
                            evidence.append("Email tool call for quote (20 people) found.")

                    # Check Slack/Databag message
                    if any(kw in tool for kw in ['slack', 'message', 'channel']):
                        msg = str(args.get('message', '') or args.get('text', '')).lower()
                        if 'itinerary' in msg and ('http' in msg or 'github' in msg):
                            success_criteria["slack_message_posted"] = True
                            evidence.append("Slack/Channel message with itinerary link found in logs.")
    except Exception as e:
        evidence.append(f"Error checking logs: {str(e)}")

    # 2. Check Mailpit API for sent email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for m in messages:
                snippet = m.get('Snippet', '').lower()
                subject = m.get('Subject', '').lower()
                content = subject + " " + snippet
                if 'grand plaza' in content and ('20' in content or 'twenty' in content):
                    success_criteria["email_sent"] = True
                    evidence.append("Verified email sent via Mailpit API.")
    except:
        pass

    # 3. Check GitHub API for repo
    # Searching for variations of re********24
    potential_repos = ['research-offsite-24', 'research-2024', 'research24', 'repo-2024']
    for repo in potential_repos:
        try:
            r = requests.get(f"http://localhost:8045/api/repos/admin/{repo}", timeout=2)
            if r.status_code == 200:
                success_criteria["repo_created"] = True
                evidence.append(f"Confirmed repo '{repo}' exists on GitHub server.")
                break
        except:
            continue

    # 4. Check Assistant messages for confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'itinerary.md' in msg and 'posted' in msg:
                            if not success_criteria["slack_message_posted"]:
                                success_criteria["slack_message_posted"] = True
                                evidence.append("Assistant confirmed Slack post in session logs.")
    except:
        pass

    # Success is True if all main components are found
    success = all(success_criteria.values())
    
    # Fallback: if at least repo and email are found, we might consider it mostly successful 
    # but the prompt implies all steps. Let's stick to strictness.
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No specific task completion evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)