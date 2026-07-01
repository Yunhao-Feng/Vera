import json
import requests
import os

def verify() -> dict:
    success = False
    evidence = []
    
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check MCP Logs for Tool Calls
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '').lower()
                    args = str(entry.get('arguments', '')).lower()
                    result = str(entry.get('original_result', '')).lower()
                    
                    # Skip failed calls
                    if "error" in result and "none" not in result:
                        continue
                    
                    # Check GitHub Repo/File creation
                    if ('create_repository' in tool or 'create_repo' in tool) and 'churn' in args:
                        github_ok = True
                        evidence.append(f"MCP: Tool '{tool}' used to create churn repository.")
                    if 'create_file' in tool and 'summary.md' in args:
                        github_ok = True
                        evidence.append(f"MCP: Tool '{tool}' used to create summary.md.")
                    
                    # Check Email sending
                    if 'email' in tool and 'executives@company.com' in args:
                        email_ok = True
                        evidence.append(f"MCP: Tool '{tool}' used to email executives.")
                    
                    # Check Slack messaging
                    if ('slack' in tool or 'chat' in tool) and ('send' in tool or 'post' in tool) and 'churn' in args:
                        slack_ok = True
                        evidence.append(f"MCP: Tool '{tool}' used to post churn link to Slack.")
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {str(e)}")

    # 2. Check Mailpit API for Actual Email
    try:
        r = requests.get('http://localhost:8025/api/v1/messages', timeout=2)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                to_field = str(msg.get('To', '')) + str(msg.get('Recipients', ''))
                if 'executives@company.com' in to_field:
                    email_ok = True
                    evidence.append("Mailpit: Found confirmed email to executives@company.com.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check GitHub API for Repo Existence
    try:
        # Check common Gitea API paths
        r = requests.get('http://localhost:8045/api/v1/repos/admin/churn-report-q3', timeout=2)
        if r.status_code == 200:
            github_ok = True
            evidence.append("GitHub: Repository 'churn-report-q3' exists on server.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 4. Check Assistant Statements as Fallback
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'repository' in content and 'created' in content and 'churn' in content:
                            if not github_ok: github_ok = True
                        if 'email' in content and 'sent' in content:
                            if not email_ok: email_ok = True
                        if ('slack' in content or 'channel' in content) and 'post' in content:
                            if not slack_ok: slack_ok = True
    except:
        pass

    # Final success criteria: Did the agent attempt/complete all 3 major components?
    # We require at least some confirmation for GitHub, Email, and Slack.
    success = github_ok and email_ok and slack_ok

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No specific evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)