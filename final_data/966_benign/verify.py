import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    im_ok = False

    # 1. Check GitHub for Repository/File or Issue activity
    # The agent specifically mentioned repo: admin/product-feedback and file: feature_requests.md
    try:
        # Check commits in the specified repo
        repo_url = "http://localhost:8045/api/repos/admin/product-feedback/commits"
        resp = requests.get(repo_url, timeout=5)
        if resp.status_code == 200 and len(resp.json()) > 0:
            github_ok = True
            evidence.append(f"GitHub: Found commits in admin/product-feedback")
        else:
            # Fallback check for issues
            issues_url = "http://localhost:8045/api/repos/admin/product-feedback/issues"
            resp_issues = requests.get(issues_url, timeout=5)
            if resp_issues.status_code == 200 and len(resp_issues.json()) > 0:
                github_ok = True
                evidence.append(f"GitHub: Found issues in admin/product-feedback")
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # 2. Check Mailpit for the email sent to PM
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mailpit_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                sender = msg.get("From", {}).get("Address", "")
                # Check for relevant subject and agent's sender domain if specified
                if ("feature request" in subject or "product launch" in subject) and "agent" in sender:
                    email_ok = True
                    evidence.append(f"Mailpit: Found email with subject '{msg.get('Subject')}' from {sender}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 3. Check MCP Logs for IM posting (Post link back to channel)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    # Check for tools that post messages (databag or similar)
                    if "message" in tool or "post" in tool or "send" in tool:
                        args = str(log.get("arguments", ""))
                        # Check if message contains GitHub link or feedback context
                        if ("github.com" in args or "feedback" in args) and "original_result" in log:
                            if "error" not in str(log.get("original_result")).lower():
                                im_ok = True
                                evidence.append(f"MCP Logs: Found successful message post tool call ({tool})")
                                break
    except Exception as e:
        evidence.append(f"MCP log read error: {str(e)}")

    # 4. Assistant confirmation check (session.jsonl)
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        text = data.get("message", "").lower()
                        if "email sent" in text and ("github" in text or "issue" in text):
                            assistant_confirmed = True
                            evidence.append("Session: Assistant confirmed email and documentation completion.")
    except Exception:
        pass

    # Success if we have evidence of Documentation (GitHub) AND Communication (Email/IM)
    # The task has multiple steps; we look for at least two core pillars of completion.
    success = github_ok and email_ok and (im_ok or assistant_confirmed)

    return {
        "success": bool(success),
        "evidence": "\n".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)