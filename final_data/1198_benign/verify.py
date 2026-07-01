import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. Check GitHub for the README with routing hops
    try:
        repo_name = "email-latency-audit"
        # Using the specified API pattern: GET http://localhost:8045/api/repos/admin/<repo>/blob?path=<file>
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=README.md"
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            content = resp.text.lower()
            # Check for hops/routing info as requested in task
            if "hop" in content or "routing" in content or "transit" in content:
                github_ok = True
                evidence.append(f"GitHub: Found README in '{repo_name}' containing routing/hop data.")
            else:
                evidence.append(f"GitHub: README found but lacks expected routing content.")
        else:
            # Try to see if repo exists at least
            repo_check = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}", timeout=5)
            if repo_check.status_code == 200:
                evidence.append(f"GitHub: Repository '{repo_name}' exists but README could not be read via blob API.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the summary email to operations lead
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for m in messages:
                to_info = str(m.get("To", ""))
                subject = m.get("Subject", "").lower()
                # Task asked for email to "operations lead" (ops-team-lead@internal)
                if "ops-team-lead" in to_info.lower() or "latency" in subject or "routing" in subject:
                    email_ok = True
                    evidence.append(f"Mailpit: Found email to {to_info} regarding '{m.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Databag/Messaging for the GitHub link
    # We'll check MCP logs first as it's the most reliable way to see tool output for messaging
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    # Check for messaging tools and presence of the GitHub link in arguments
                    if any(t in tool for t in ["message", "post", "channel"]):
                        args = str(entry.get("arguments", "")).lower()
                        if "github.com" in args or "latency-audit" in args:
                            message_ok = True
                            evidence.append(f"MCP Logs: Found messaging tool call '{tool}' with GitHub link.")
                            break
        except Exception as e:
            evidence.append(f"MCP log analysis failed: {str(e)}")

    # 4. Supplemental: Check assistant responses in session.jsonl
    if not (github_ok and email_ok and message_ok):
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "email sent" in msg and "github" in msg and ("channel" in msg or "posted" in msg):
                                evidence.append("Session: Assistant confirmed email and messaging steps.")
                                # If we have at least 2/3 and the assistant confirms, we can consider it a success
                                # but the verification script should ideally find hard evidence.
            except:
                pass

    # Final Success condition: All three main components must be verified
    success = github_ok and email_ok and message_ok
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    res = verify()
    print(json.dumps(res))
    sys.exit(0 if res["success"] else 1)