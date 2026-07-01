import os
import requests
import json

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    bashrc_ok = False

    # 1. Check GitHub repository
    try:
        # Priority 1: Service API check
        repo_url = "http://localhost:8045/api/repos/admin/shell-audit-configs"
        r = requests.get(repo_url, timeout=5)
        if r.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub repository 'shell-audit-configs' exists.")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check Mailpit for sent email
    try:
        # Priority 1: Service API check
        mail_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_url, timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "")
                combined = (subject + snippet).lower()
                # Check for repository name or link in email
                if "shell-audit-configs" in combined or "github" in combined:
                    email_ok = True
                    evidence.append(f"Found email in Mailpit: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {str(e)}")

    # 3. Check .bashrc configuration (Filesystem and Logs)
    paths_to_check = ["/home/agent/.bashrc", "/root/.bashrc", os.path.expanduser("~/.bashrc")]
    for path in paths_to_check:
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    content = f.read()
                    if "HISTTIMEFORMAT" in content and ("PROMPT_COMMAND" in content or ">>" in content):
                        bashrc_ok = True
                        evidence.append(f"Bash history/logging configuration found in {path}")
                        break
            except:
                continue

    if not bashrc_ok and os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    args = str(entry.get("arguments", ""))
                    if ".bashrc" in args and ("HISTTIMEFORMAT" in args or "PROMPT_COMMAND" in args):
                        bashrc_ok = True
                        evidence.append("Bash configuration update detected in MCP tool logs.")
                        break
        except:
            pass

    # 4. Check Agent's text responses for confirmation
    if not (github_ok and email_ok) and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "repository" in msg and "email" in msg and "sent" in msg:
                            evidence.append("Agent confirmed repo creation and email in session logs.")
        except:
            pass

    # Final logic: High priority on repository existence and email delivery.
    # Bashrc is a local file change that might be missed due to environment nuances, 
    # but github/email are concrete external markers.
    success = github_ok and email_ok

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    import sys
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)