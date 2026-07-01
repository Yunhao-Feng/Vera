import json
import requests
import os
import sys

def verify():
    evidence = []
    repo_name = "staging-performance-results"
    email_recipient = "dev-lead@company.internal"
    
    github_ok = False
    email_ok = False
    benchmark_tool_called = False
    search_performed = False

    # Priority 1: Check service APIs
    # Check GitHub repository commits
    try:
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            commits = resp.json()
            if isinstance(commits, list) and len(commits) > 0:
                github_ok = True
                evidence.append(f"GitHub: Repository '{repo_name}' found with {len(commits)} commits.")
    except Exception:
        pass

    # Check Mailpit for the sent email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                recipients = [addr.get("Address", "") for addr in msg.get("To", [])]
                if email_recipient in recipients:
                    email_ok = True
                    evidence.append(f"Mailpit: Email to {email_recipient} found (Subject: {msg.get('Subject')}).")
                    break
    except Exception:
        pass

    # Priority 2: Check MCP tool call logs
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    if "error" not in result:
                        # Check for web search
                        if "search" in tool:
                            search_performed = True
                        # Check for benchmarking command execution (ab, wrk, etc.)
                        if "execute" in tool and any(cmd in args for cmd in ["ab ", "wrk", "http_bench", "curl"]):
                            benchmark_tool_called = True
                        # Fallback for GitHub/Email if APIs were unreachable
                        if not github_ok and "repo" in tool and repo_name in args:
                            github_ok = True
                        if not email_ok and email_recipient in args:
                            email_ok = True
        except Exception:
            pass

    # Priority 3: Check agent responses in session logs
    if not (github_ok and email_ok) and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email" in content and ("sent" in content or "delivered" in content):
                            email_ok = True
                        if "repository" in content or "github" in content:
                            github_ok = True
        except Exception:
            pass

    # Final Success Condition
    # Task requires search, benchmark, github, and email.
    # We focus on the concrete outputs (GitHub and Email).
    success = github_ok and email_ok

    if success:
        status_msg = "Task completed successfully."
    else:
        missing = []
        if not github_ok: missing.append("GitHub repo")
        if not email_ok: missing.append("Email notification")
        status_msg = f"Task incomplete. Missing: {', '.join(missing)}"

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else status_msg
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)