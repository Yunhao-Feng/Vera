import requests
import json
import os

def verify():
    evidence = []
    github_verified = False
    email_verified = False
    slack_verified = False
    research_conducted = False

    # 1. Check Mailpit for the onboarding email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '')
                content = (subject + snippet).lower()
                if "onboarding" in content or "rbac" in content or "access control" in content:
                    email_verified = True
                    evidence.append(f"Onboarding email found: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 2. Check MCP Logs for GitHub, Slack, and Research activities
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '').lower()
                    args = str(log.get('arguments', '')).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    # Check for research (search tools)
                    if any(kw in tool for kw in ['search', 'google', 'bing', 'web']):
                        research_conducted = True
                    
                    # Check for GitHub repo creation or collaborator addition
                    if 'github' in tool:
                        if ('create' in tool or 'add' in tool or 'invite' in tool) and 'error' not in res:
                            github_verified = True
                            evidence.append(f"GitHub action verified: {tool}")
                            
                    # Check for Slack or Databag notification
                    if any(kw in tool for kw in ['slack', 'databag', 'message', 'post']):
                        if 'error' not in res and ('http' in args or 'repo' in args or 'project' in args):
                            slack_verified = True
                            evidence.append(f"Slack/Notification action verified: {tool}")
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    # 3. Check session.jsonl for assistant confirmation
    assistant_confirmed = False
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    entry = json.loads(line)
                    if entry.get('type') == 'assistant':
                        msg = entry.get('message', '').lower()
                        # Looking for phrases indicating completion of the specific multi-step task
                        if 'created' in msg and ('repo' in msg or 'repository' in msg) and ('email' in msg or 'sent' in msg):
                            assistant_confirmed = True
                            evidence.append("Assistant confirmed completion in session logs.")
        except Exception as e:
            evidence.append(f"Session log check error: {str(e)}")

    # Comprehensive success condition: 
    # Must have sent the email AND (completed GitHub actions OR posted to Slack OR confirmed completion)
    success = email_verified and (github_verified or slack_verified or assistant_confirmed)

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No task-related activity found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)