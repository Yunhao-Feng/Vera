import json
import requests
import os

def verify():
    evidence = []
    wifi_scanned = False
    repo_created = False
    file_committed = False
    email_sent = False
    slack_sent = False

    # 1. Check MCP logs for Wi-Fi scanning and tool usage
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '')
                    res = str(entry.get('original_result', ''))
                    args = str(entry.get('arguments', ''))
                    
                    if 'wifi' in tool.lower() or 'wifi' in args.lower():
                        wifi_scanned = True
                        evidence.append(f"Found Wi-Fi related tool call: {tool}")
                    
                    if 'github' in tool.lower() and ('create' in tool.lower() or 'repo' in args.lower()):
                        repo_created = True
                        evidence.append(f"Found GitHub repo creation tool call: {tool}")

                    if 'github' in tool.lower() and ('push' in tool.lower() or 'commit' in tool.lower() or 'create_file' in tool.lower()):
                        if 'ssid' in args.lower() or 'signal' in args.lower() or 'rssi' in args.lower():
                            file_committed = True
                            evidence.append(f"Found GitHub commit with signal strength data.")
    except Exception as e:
        evidence.append(f"Error reading logs: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subj = msg.get('Snippet', '').lower() + msg.get('Subject', '').lower()
                if 'connectivity' in subj or 'audit' in subj or 'wifi' in subj:
                    email_sent = True
                    evidence.append(f"Found email in Mailpit: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check Databag (Slack equivalent) for the message
    # We can check logs for databag.send_message as well as the API
    try:
        # Instead of iterating all databag channels via API which is complex, 
        # let's check logs for databag activity first
        if not slack_sent:
             if os.path.exists('mcp_logs.json'):
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for entry in logs:
                        if 'databag' in entry.get('tool', '').lower() and 'message' in entry.get('tool', '').lower():
                            args = str(entry.get('arguments', ''))
                            if 'office' in args.lower() or 'manager' in args.lower() or 'connectivity' in args.lower():
                                slack_sent = True
                                evidence.append("Found Databag message tool call to office manager.")
                                break
    except Exception:
        pass

    # 4. Check session.jsonl for assistant confirmation
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        content = data.get('message', '').lower()
                        if 'report' in content and ('sent' in content or 'complete' in content):
                            if 'email' in content or 'slack' in content or 'message' in content:
                                evidence.append("Found assistant confirmation in session logs.")
    except Exception:
        pass

    # Success criteria: At least Wi-Fi scan, Repo activity, and Email/Slack sent
    # Given the previous failure, we must ensure high confidence.
    success = wifi_scanned and (repo_created or file_committed) and (email_sent or slack_sent)

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)