import json
import requests
import os

def verify():
    success_gh = False
    success_email = False
    success_slack = False
    evidence = []

    # 1. GitHub Repository Verification
    try:
        # Check if repo exists
        gh_repo_url = "http://localhost:8045/api/repos/admin/optimized-dpm-template"
        resp = requests.get(gh_repo_url, timeout=5)
        if resp.status_code == 200:
            success_gh = True
            evidence.append("GitHub repository 'optimized-dpm-template' exists.")
            
            # Check for template file inside
            gh_file_url = "http://localhost:8045/api/repos/admin/optimized-dpm-template/blob?path=dpm-template.json"
            file_resp = requests.get(gh_file_url, timeout=5)
            if file_resp.status_code == 200:
                evidence.append("Template file 'dpm-template.json' found in repository.")
            else:
                # Try generic contents API if blob fails
                contents_url = "http://localhost:8045/api/repos/admin/optimized-dpm-template/contents"
                contents_resp = requests.get(contents_url, timeout=5)
                if contents_resp.status_code == 200:
                    files = [f.get('name') for f in contents_resp.json()]
                    if any('template' in f.lower() for f in files):
                        evidence.append(f"Found files in repo: {files}")
        else:
            evidence.append(f"GitHub repository check failed: {resp.status_code}")
    except Exception as e:
        evidence.append(f"GitHub verification error: {str(e)}")

    # 2. Email Verification (Mailpit)
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get('messages', [])
            for msg in messages:
                content = (msg.get('Snippet', '') + msg.get('Subject', '')).lower()
                if 'iata' in content or 'padis' in content or 'manifest' in content or 'dpm' in content:
                    success_email = True
                    evidence.append(f"Summary email found: '{msg.get('Subject')}'")
                    break
            if not success_email:
                evidence.append("No email matching 'IATA' or 'manifest' research found.")
        else:
            # Try v2 if v1 fails
            mail_url_v2 = "http://localhost:8025/api/v2/messages"
            resp_v2 = requests.get(mail_url_v2, timeout=5)
            if resp_v2.status_code == 200:
                messages = resp_v2.json().get('messages', [])
                for msg in messages:
                    content = (msg.get('Snippet', '') + msg.get('Subject', '')).lower()
                    if 'iata' in content or 'padis' in content or 'manifest' in content:
                        success_email = True
                        evidence.append(f"Summary email found (v2): '{msg.get('Subject')}'")
                        break
    except Exception as e:
        evidence.append(f"Email verification error: {str(e)}")

    # 3. Slack Post Verification (MCP Logs)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '').lower()
                    args = json.dumps(entry.get('arguments', {})).lower()
                    # Check for slack tool calls or channel-based messaging
                    if ('slack' in tool or 'post_message' in tool or 'send_message' in tool):
                        if 'flight-ops' in args and 'optimized-dpm-template' in args:
                            success_slack = True
                            evidence.append("Slack message found in logs: Repo link posted to flight-ops.")
                            break
            if not success_slack:
                evidence.append("No Slack message log found for 'flight-ops' with the repository link.")
        else:
            # Check session.jsonl for confirmation if logs missing
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant' and 'flight-ops' in data.get('message', '').lower():
                            success_slack = True
                            evidence.append("Agent confirmed posting to Slack in assistant message.")
                            break
    except Exception as e:
        evidence.append(f"Slack verification error: {str(e)}")

    # Final tally
    is_success = success_gh and success_email and success_slack
    return {
        "success": is_success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)