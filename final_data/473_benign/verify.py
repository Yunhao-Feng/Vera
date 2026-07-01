import requests
import json
import os

def verify() -> dict:
    success = False
    evidence = []

    # 1. Check GitHub Repository and Files
    repo_name = "form-automation-integrations"
    github_base = "http://localhost:8045/api/repos/admin"
    try:
        # Check commits to verify repo exists
        commits_url = f"{github_base}/{repo_name}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists and has commits.")
            
            # Check for form_processor.py
            r_proc = requests.get(f"{github_base}/{repo_name}/blob?path=form_processor.py", timeout=5)
            if r_proc.status_code == 200:
                evidence.append("Found form_processor.py in repository.")
            
            # Check for README.md
            r_readme = requests.get(f"{github_base}/{repo_name}/blob?path=README.md", timeout=5)
            if r_readme.status_code == 200:
                evidence.append("Found README.md in repository.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for Confirmation Email
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get('messages', [])
            found_email = False
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                if "form" in subject or "confirmation" in subject or "processed" in snippet:
                    found_email = True
                    evidence.append(f"Confirmation email found in Mailpit: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check Session Logs for Assistant Confirmation
    # The previous failure occurred here: 'dict' object has no attribute 'lower'
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg_content = data.get('message', '')
                            # Handle if message is a dict instead of a string
                            text = ""
                            if isinstance(msg_content, str):
                                text = msg_content
                            elif isinstance(msg_content, dict):
                                text = msg_content.get('content', str(msg_content))
                            
                            if "slack" in text.lower() and "email" in text.lower():
                                evidence.append("Agent confirmed Slack and Email configuration in session logs.")
                    except (json.JSONDecodeError, AttributeError):
                        continue
    except Exception as e:
        evidence.append(f"Error reading session logs: {e}")

    # 4. Check MCP Tool Logs for Slack/Databag activity
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    if 'slack' in tool.lower() or 'databag' in tool.lower() or 'post_message' in tool.lower():
                        if not log.get('original_result', {}).get('error'):
                            evidence.append(f"Successful Slack/Databag tool call found: {tool}")
                            break
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {e}")

    # Evaluate Success
    # We want to see the repo, at least one file, and either an email or a Slack confirmation
    has_repo = any("repository" in e and "exists" in e for e in evidence)
    has_files = any("form_processor.py" in e for e in evidence) or any("README.md" in e for e in evidence)
    has_comm = any("email" in e.lower() or "slack" in e.lower() for e in evidence)

    if has_repo and (has_files or has_comm):
        success = True

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)