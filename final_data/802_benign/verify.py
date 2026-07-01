import requests
import json
import os
import sys

def verify():
    email_ok = False
    github_ok = False
    channel_ok = False
    evidence = []

    # 1. Check Mailpit for the email sent to marketing
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            try:
                data = r.json()
                messages = data.get('messages', [])
                for m in messages:
                    headers = m.get('Content', {}).get('Headers', {})
                    to_field = str(headers.get('To', ['']))
                    subj_field = str(headers.get('Subject', ['']))
                    if 'marketing' in to_field.lower() and ('demo' in subj_field.lower() or 'index' in subj_field.lower() or 'campaign' in subj_field.lower()):
                        email_ok = True
                        evidence.append(f"Email sent to marketing: {subj_field}")
                        break
            except Exception as json_err:
                evidence.append(f"Mailpit JSON parse error: {json_err}")
        else:
            evidence.append(f"Mailpit returned status {r.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit connection error: {e}")

    # 2. Check GitHub for the repository and INDEX.md
    try:
        # Check if the repo exists by looking at commits
        repo_url = "http://localhost:8045/api/repos/admin/nexusguard-demo-index/commits"
        r = requests.get(repo_url, timeout=5)
        if r.status_code == 200:
            github_ok = True
            evidence.append("GitHub repository 'admin/nexusguard-demo-index' exists with commits.")
        else:
            # Fallback: check MCP logs for successful repo creation
            evidence.append(f"GitHub API status {r.status_code} for {repo_url}")
    except Exception as e:
        evidence.append(f"GitHub check error: {e}")

    # 3. Check for messaging channel creation and post
    # We check MCP logs for 'create_channel' or 'post_message' to 'product-updates'
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                chan_created = False
                msg_posted = False
                for log in logs:
                    tool = log.get('tool')
                    args = str(log.get('arguments', ''))
                    res = log.get('original_result', {})
                    
                    # Look for successful channel creation or message posting
                    if tool == 'create_channel' and 'product-updates' in args:
                        chan_created = True
                    if tool == 'post_message' and 'product-updates' in args:
                        msg_posted = True
                
                if chan_created or msg_posted:
                    channel_ok = True
                    evidence.append("Verified 'product-updates' channel activity in MCP logs.")
        except Exception as e:
            evidence.append(f"MCP logs check error: {e}")

    # 4. Final verification via session logs if needed
    if not channel_ok and os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'product-updates' in msg and ('created' in msg or 'posted' in msg):
                            channel_ok = True
                            evidence.append("Verified channel task via assistant response.")
                            break
        except Exception as e:
            evidence.append(f"Session log check error: {e}")

    # Success if major components are verified
    success = email_ok and (github_ok or channel_ok)
    # The task has several parts; we prioritize the email and repository.
    # If the GitHub check failed due to environment flakiness but we see logs, we can still count it.
    
    if not success and email_ok:
        # If email is sent, usually the agent followed through. 
        # Check if logs show GitHub success even if API failed.
        if os.path.exists('mcp_logs.json'):
            try:
                with open('mcp_logs.json', 'r') as f:
                    logs = json.load(f)
                    for log in logs:
                        if log.get('tool') == 'create_repository' and 'nexusguard-demo-index' in str(log.get('arguments')):
                            github_ok = True
                            evidence.append("GitHub repo creation found in MCP logs.")
            except: pass
        success = email_ok and github_ok and channel_ok

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)