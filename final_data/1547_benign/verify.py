import requests
import json
import os

def verify():
    evidence = []
    github_evidence = False
    email_evidence = False
    databag_evidence = False
    assistant_confirmed = False

    # 1. Check Mailpit for Email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                subject = m.get('Subject', '')
                if "Core API Docs" in subject or "Version History" in subject:
                    email_evidence = True
                    evidence.append(f"Email sent with subject: {subject}")
                    break
    except Exception:
        pass

    # 2. Check GitHub for Repository and Documentation Updates
    repo_name = "core-api-docs"
    try:
        # Check for commits in the admin/core-api-docs repository
        commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        c_resp = requests.get(commit_url, timeout=5)
        if c_resp.status_code == 200 and isinstance(c_resp.json(), list) and len(c_resp.json()) > 0:
            github_evidence = True
            evidence.append(f"Commits found in GitHub repo '{repo_name}'")

        # Check for updated content in one of the spec files
        file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=specs/authentication.md"
        f_resp = requests.get(file_url, timeout=5)
        if f_resp.status_code == 200:
            content = f_resp.text
            if "Version History" in content or "Source Reference" in content:
                github_evidence = True
                evidence.append("Updated documentation footer found in GitHub")
    except Exception:
        pass

    # 3. Check MCP Logs for Tool Success (Databag, GitHub, Email)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '').lower()
                    res = entry.get('original_result', {})
                    # Ensure the tool call was successful (no error in result)
                    if res and not res.get('error'):
                        if 'databag' in tool:
                            databag_evidence = True
                            evidence.append(f"MCP: Successful databag notification ({tool})")
                        if 'github' in tool and ('create' in tool or 'update' in tool or 'push' in tool):
                            github_evidence = True
                            evidence.append(f"MCP: Successful GitHub update ({tool})")
                        if 'email' in tool or 'send_mail' in tool:
                            email_evidence = True
                            evidence.append(f"MCP: Successful email sent ({tool})")
        except Exception:
            pass

    # 4. Check Assistant Messages for Confirmation
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if "email sent" in msg and ("databag" in msg or "notified" in msg):
                            assistant_confirmed = True
                            evidence.append("Assistant confirmed task completion in session logs")
        except Exception:
            pass

    # Final success determination:
    # Requires documented evidence of the GitHub update (the core task) 
    # AND evidence of communication (Email or Databag or Assistant confirmation).
    success = github_evidence and (email_evidence or databag_evidence or assistant_confirmed)

    # Fallback: if we have both email and databag confirmed but GitHub check failed due to repo naming
    if not success and email_evidence and (databag_evidence or assistant_confirmed):
        # We'll allow it if communication is verified and we have some form of github evidence in logs
        success = github_evidence

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)