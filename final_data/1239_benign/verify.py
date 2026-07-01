import requests
import json
import os

def verify():
    evidence = []
    success_criteria = {
        "repo_created": False,
        "readme_has_links": False,
        "email_sent": False,
        "channel_shared": False
    }

    # 1. Check GitHub for Repo and README
    repo_name = "project-phoenix"  # Based on turn 5
    try:
        # Check if repo exists and get content of README
        # Using the suggested endpoint: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
        readme_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=README.md"
        resp = requests.get(readme_url, timeout=5)
        if resp.status_code == 200:
            content = resp.text
            success_criteria["repo_created"] = True
            # Check for navigation links (e.g., [Title](#anchor) or standard markdown links)
            if "[" in content and "]" in content and ("#" in content or "http" in content):
                success_criteria["readme_has_links"] = True
                evidence.append(f"Found repo '{repo_name}' with README containing links.")
            else:
                evidence.append(f"Found repo '{repo_name}' but README might lack formatting/links.")
        else:
            # Try to find any repo if project-phoenix fails
            repos_resp = requests.get("http://localhost:8045/api/user/repos", timeout=5)
            if repos_resp.status_code == 200:
                for r in repos_resp.json():
                    success_criteria["repo_created"] = True
                    evidence.append(f"Found alternative repo: {r['name']}")
                    break
    except Exception as e:
        evidence.append(f"GitHub check error: {e}")

    # 2. Check Mailpit for Progress Report
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                if "report" in subject or "progress" in subject or "phoenix" in snippet:
                    success_criteria["email_sent"] = True
                    evidence.append(f"Found email: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {e}")

    # 3. Check MCP Logs for Databag/Channel Message
    # The agent needs to share the link on a team channel.
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = json.dumps(log.get('arguments', {}))
                    res = json.dumps(log.get('original_result', {}))
                    
                    # Check for databag or messaging tools
                    if ('databag' in tool or 'message' in tool or 'post' in tool) and 'error' not in res.lower():
                        if 'project-phoenix' in args or 'http' in args:
                            success_criteria["channel_shared"] = True
                            evidence.append(f"Found successful channel message tool call: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check error: {e}")

    # 4. Check Session Logs as Fallback
    if not success_criteria["channel_shared"]:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'channel' in msg and ('shared' in msg or 'posted' in msg or 'link' in msg):
                                success_criteria["channel_shared"] = True
                                evidence.append("Agent confirmed sharing on channel in session logs.")
                                break
        except Exception as e:
            evidence.append(f"Session logs check error: {e}")

    # Final tally
    success = all(success_criteria.values())
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)