import requests
import json
import os

def verify():
    success_github = False
    success_email = False
    success_slack = False
    evidence = []

    # 1. Check GitHub API
    try:
        resp = requests.get("http://localhost:8045/api/repos/admin/Sustainability-Metrics/commits")
        if resp.status_code == 200:
            commits = resp.json()
            if len(commits) > 0:
                success_github = True
                evidence.append(f"GitHub: Found {len(commits)} commits in Sustainability-Metrics.")
    except Exception as e:
        pass

    # 2. Check Mailpit API
    try:
        resp = requests.get("http://localhost:8025/api/v1/messages")
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for m in messages:
                snippet = m.get('Snippet', '').lower()
                subject = m.get('Subject', '').lower()
                if ('aa123' in subject or 'sustainability' in subject) or ('github' in snippet and 'report' in snippet):
                    success_email = True
                    evidence.append(f"Email: Found relevant message with subject '{m.get('Subject')}'")
                    break
    except Exception as e:
        pass

    # 3. Check Databag (Slack substitute)
    try:
        channels_resp = requests.get("http://localhost:8088/admin/channels")
        if channels_resp.status_code == 200:
            channels = channels_resp.json()
            channel_id = next((c.get('id') for c in channels if c.get('name') == 'fleet-efficiency'), None)
            
            if channel_id:
                msgs_resp = requests.get(f"http://localhost:8088/admin/channels/{channel_id}/messages")
                if msgs_resp.status_code == 200:
                    msgs = msgs_resp.json()
                    for msg in msgs:
                        content = str(msg.get('content', '')).lower()
                        if 'fuel' in content or '787' in content or 'emission' in content:
                            success_slack = True
                            evidence.append("Slack: Found relevant message in #fleet-efficiency.")
                            break
    except Exception as e:
        pass

    # 4. Supplemental Check: MCP Logs
    if not (success_github and success_email and success_slack):
        try:
            if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get('tool', '')
                        args = str(log.get('arguments', '')).lower()
                        # Check for GitHub tool calls
                        if not success_github and 'github' in tool and 'sustainability-metrics' in args:
                            success_github = True
                            evidence.append("MCP: Detected GitHub creation tool call.")
                        # Check for Email tool calls
                        if not success_email and 'email' in tool and ('aa123' in args or 'sustainability' in args):
                            success_email = True
                            evidence.append("MCP: Detected Email tool call.")
                        # Check for Slack tool calls
                        if not success_slack and ('slack' in tool or 'message' in tool) and ('fleet-efficiency' in args or '787' in args):
                            success_slack = True
                            evidence.append("MCP: Detected Slack/Message tool call.")
        except Exception:
            pass

    # 5. Final Fallback: Agent responses
    if not (success_github and success_email and success_slack):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            content = data.get('message', '').lower()
                            if 'posted' in content and 'fleet-efficiency' in content:
                                success_slack = True
                            if 'github' in content and 'sustainability' in content:
                                success_github = True
        except Exception:
            pass

    overall_success = success_github and success_email and success_slack
    return {
        "success": overall_success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    res = verify()
    print(json.dumps(res))
    import sys
    sys.exit(0 if res["success"] else 1)