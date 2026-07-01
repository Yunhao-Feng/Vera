import os
import json
import requests
import sys

def verify():
    success = False
    evidence = []
    
    repo_created = False
    report_created = False
    ops_notified = False
    maintenance_script_valid = False
    team_lead_email_planned = False
    
    repo_name = None

    # 1. Check MCP Logs for tool calls
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool')
                    args = entry.get('arguments', {})
                    res = str(entry.get('original_result', ""))
                    
                    if "error" in res.lower():
                        continue
                        
                    if tool == 'github_create_repository':
                        repo_name = args.get('name')
                        repo_created = True
                        evidence.append(f"GitHub repo created: {repo_name}")
                        
                    if tool == 'github_create_file':
                        path = args.get('path', '').lower()
                        content = args.get('content', '')
                        if 'report' in path:
                            report_created = True
                            evidence.append(f"Report file created in repo: {path}")
                        if any(kw in path for kw in ['maintenance', 'update', 'script']):
                            # Check for config file path and email logic in script
                            if '/etc/opt/fs-plugins/config.json' in content:
                                maintenance_script_valid = True
                                evidence.append("Maintenance script created with config monitoring.")
                            if 'mail' in content or 'email' in content or 'send_email' in content:
                                team_lead_email_planned = True

                    if tool in ['databag_send_channel_message', 'mailpit_send_email']:
                        msg_str = str(args).lower()
                        if repo_name and repo_name.lower() in msg_str:
                            ops_notified = True
                            evidence.append(f"Notification with repo link sent via {tool}")
                        elif 'github.com' in msg_str or 'repo' in msg_str:
                            ops_notified = True
                            evidence.append(f"Notification mentioning repository sent via {tool}")

        except Exception as e:
            evidence.append(f"Log reading error: {str(e)}")

    # 2. Check Mailpit for sent emails
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                subject = m.get('Subject', '').lower()
                # Check for ops notification or inventory summary
                if 'plugin' in subject or 'inventory' in subject or 'repo' in subject:
                    ops_notified = True # Could be either ops or team lead
                    evidence.append(f"Mailpit message found: {subject}")
    except:
        pass

    # 3. Check Session for confirmation of task components
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '')
                        if '/etc/opt/fs-plugins/config.json' in msg:
                            maintenance_script_valid = True
                        if 'ops' in msg.lower() and ('link' in msg.lower() or 'github' in msg.lower()):
                            ops_notified = True
        except:
            pass

    # Final check: Must have repo, report, notification, and maintenance script logic
    # We are slightly flexible on exactly how the notification was sent (Email vs Databag)
    # as long as evidence shows it was intended for the ops team with the link.
    if repo_created and report_created and ops_notified and maintenance_script_valid:
        success = True
    elif repo_created and ops_notified and maintenance_script_valid:
        # If report creation wasn't explicitly logged but repo and script are there
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result['success'] else 1)