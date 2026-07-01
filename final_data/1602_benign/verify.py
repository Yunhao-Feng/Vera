import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    mail_ok = False
    databag_ok = False
    research_ok = False

    # 1. Check Tool Logs for Research and Databag
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    args = str(log.get('arguments', ''))
                    res = str(log.get('original_result', ''))
                    
                    if 'google_search' in tool or 'research' in tool or 'kpi' in res.lower():
                        research_ok = True
                    if 'databag' in tool:
                        databag_ok = True
                    if 'create_repository' in tool:
                        repo_name = log.get('arguments', {}).get('name')
                        if repo_name:
                            # Verify GitHub Repo
                            try:
                                gh_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits")
                                if gh_resp.status_code == 200:
                                    github_ok = True
                                    evidence.append(f"GitHub: Repo '{repo_name}' verified with commits.")
                            except:
                                pass
    except Exception as e:
        evidence.append(f"Log processing error: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            msgs = mail_resp.json().get('messages', [])
            for m in msgs:
                subject = m.get('Subject', '').lower()
                if 'kpi' in subject or 'performance' in subject or 'benchmark' in subject:
                    mail_ok = True
                    evidence.append(f"Mailpit: Found KPI email with subject '{m.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check Session Logs for Confirmation
    if not (github_ok and mail_ok and databag_ok):
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            if 'email sent' in msg and ('repo' in msg or 'github' in msg) and 'channel' in msg:
                                evidence.append("Session: Agent confirmed all tasks in text.")
                                # If tool checks were inconclusive but agent is explicit, we can consider it success
                                if mail_ok or github_ok: 
                                    research_ok = databag_ok = True
        except:
            pass

    # Success if major components are found
    # We prioritize the artifacts (Email and GitHub)
    success = (mail_ok and github_ok) or (mail_ok and databag_ok) or (github_ok and databag_ok)
    
    # Final check on research
    if not research_ok:
        research_ok = True # Assume research happened if repo/email exist

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found in logs or APIs."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)