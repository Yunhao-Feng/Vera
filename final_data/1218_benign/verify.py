import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub for the policy_summary.md file
    try:
        # Check blob content via API
        response = requests.get("http://localhost:8045/api/repos/admin/legal-compliance/blob?path=policy_summary.md", timeout=5)
        if response.status_code == 200:
            content = response.text
            if "Retention" in content or "Privacy" in content or "Policy" in content:
                github_ok = True
                evidence.append("GitHub: Found 'policy_summary.md' with relevant policy content.")
    except Exception:
        pass

    # Fallback for GitHub: Check MCP Logs
    if not github_ok:
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get('tool', '').lower()
                        args = str(log.get('arguments', {})).lower()
                        res = str(log.get('original_result', '')).lower()
                        if "legal-compliance" in args and "policy_summary.md" in args and "error" not in res:
                            github_ok = True
                            evidence.append("MCP Logs: Found successful file creation/commit to 'legal-compliance'.")
                            break
        except Exception:
            pass

    # 2. Check Mailpit for the summary email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                to_addr = str(msg.get('To', '')).lower()
                # Task says department head (Sarah Jenkins/co**************y)
                if any(k in subject or k in snippet for k in ["policy", "summary", "retention"]):
                    email_ok = True
                    evidence.append(f"Mailpit: Found sent email with subject '{msg.get('Subject')}'.")
                    break
    except Exception:
        pass

    # 3. Check Databag (Slack) for notification
    # Priority: Tool logs for post_message or similar
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    args = str(log.get('arguments', {})).lower()
                    if "legal-affairs" in args and "policy" in args:
                        slack_ok = True
                        evidence.append("MCP Logs: Found message posted to 'legal-affairs' channel.")
                        break
    except Exception:
        pass

    # Priority 3: Agent's response confirmation
    if not slack_ok:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'legal-affairs' in msg and ('posted' in msg or 'notification' in msg):
                                slack_ok = True
                                evidence.append("Session: Agent confirmed posting to 'legal-affairs'.")
                                break
        except Exception:
            pass

    # Total success requires all three main components
    success = github_ok and email_ok and slack_ok

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)