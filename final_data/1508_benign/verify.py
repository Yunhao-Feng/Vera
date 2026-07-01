import json
import os
import requests

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check Mailpit for the proposal email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check for "Project Lead" and "security" or "proposal"
                if "project lead" in snippet or "project lead" in subject:
                    email_success = True
                    evidence.append(f"Found email: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check GitHub for the configuration file
    # Based on the task, it's usually in a repo like 'crm-infrastructure' or 'admin/role-proposals'
    # We'll search for repos and then check content
    try:
        # First, let's look at MCP logs to see which repo was used
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    if log.get("tool") in ["github.create_file", "github.update_file", "github.create_repository"]:
                        args = log.get("arguments", {})
                        res = log.get("original_result", "")
                        if "error" not in str(res).lower():
                            repo = args.get("repository") or args.get("name")
                            path = args.get("path")
                            content = args.get("content", "")
                            if "project lead" in str(content).lower() or "project lead" in str(path).lower():
                                github_success = True
                                evidence.append(f"GitHub tool call found: repo={repo}, path={path}")
                                break
        
        # Also try direct API check if we can guess the repo/file
        # (Fall back to checking common names or listing if possible)
        # Given the Turn 2 text, it's likely 'crm-infrastructure'
        repo_names = ["crm-infrastructure", "admin-config", "crm-governance"]
        for repo in repo_names:
            url = f"http://localhost:8045/api/repos/admin/{repo}/commits"
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                github_success = True
                evidence.append(f"Confirmed GitHub repo existence and commits: {repo}")
                break
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 3. Check session.jsonl for confirmation if API checks are inconclusive
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and "project lead" in msg:
                            evidence.append("Found confirmation in assistant message.")
                            # Don't set success based only on text, but use as backup
    except Exception:
        pass

    success = github_success and email_success

    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)