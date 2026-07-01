import json
import requests
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. Check GitHub Repository
    # Check if the repo exists and has a technical specification
    repo_name = 'checkout-optimization-guide'
    try:
        # Priority 1 method: check commits or specific blob
        repo_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}"
        r = requests.get(repo_url)
        if r.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check for content (e.g., a README or specification file)
            contents_url = f"{repo_url}/contents"
            r_cont = requests.get(contents_url)
            if r_cont.status_code == 200 and len(r_cont.json()) > 0:
                evidence.append("Repository contains files.")
        else:
            # Try alternate path from prompt
            r_alt = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits")
            if r_alt.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub repository '{repo_name}' exists (found via commits).")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                # Search for keywords related to the task
                if "checkout" in subject or "optimization" in subject or "modular cart" in subject:
                    email_ok = True
                    evidence.append(f"Found email sent with subject: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP Logs for Databag Messaging activity
    # Also check if the agent confirmed it in session.jsonl
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", ""))
                    # Look for tools that send messages or interact with databag
                    if ("databag" in tool or "message" in tool or "channel" in tool) and repo_name in args:
                        message_ok = True
                        evidence.append(f"Found messaging activity in MCP logs for tool '{tool}'.")
                        break
    except Exception as e:
        evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check Assistant messages for confirmation if logs were inconclusive
    if not message_ok or not email_ok:
        try:
            if os.path.exists('session.jsonl'):
                with open('session.jsonl', 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if repo_name in msg:
                                if "emailed" in msg or "sent email" in msg:
                                    email_ok = True
                                if "posted" in msg or "channel" in msg or "messaging" in msg:
                                    message_ok = True
                if email_ok: evidence.append("Assistant confirmed email in session logs.")
                if message_ok: evidence.append("Assistant confirmed link posting in session logs.")
        except Exception:
            pass

    success = github_ok and email_ok and message_ok

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)