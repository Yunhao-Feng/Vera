import json
import requests
import os

def verify():
    success = False
    evidence = []
    
    email_verified = False
    github_verified = False
    search_verified = False
    message_verified = False

    # 1. Check Mailpit (Email)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                to_addrs = [t.get("Address", "") for t in msg.get("To", [])]
                if any("pm@company.com" in addr for addr in to_addrs):
                    email_verified = True
                    evidence.append("Confirmed email to pm@company.com in Mailpit.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API unreachable: {e}")

    # 2. Check GitHub API
    # Trying the path suggested in instructions: http://localhost:8045/api/repos/admin/<repo>/commits
    repo_name = "survey-feedback-report-2025"
    try:
        r = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
        if r.status_code == 200:
            github_verified = True
            evidence.append(f"GitHub repository '{repo_name}' verified via commits API.")
        else:
            # Try alternate path common in Gitea
            r2 = requests.get(f"http://localhost:8045/api/v1/repos/admin/{repo_name}", timeout=5)
            if r2.status_code == 200:
                github_verified = True
                evidence.append(f"GitHub repository '{repo_name}' verified via v1 API.")
    except Exception as e:
        evidence.append(f"GitHub API unreachable: {e}")

    # 3. Check MCP Logs for Search and Message Posting
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", "")).lower()
                    res = str(entry.get("original_result", ""))
                    
                    if "error" not in res.lower():
                        if "search" in tool and ("market" in args or "trend" in args):
                            search_verified = True
                        if ("message" in tool or "post" in tool) and "git" in args:
                            message_verified = True
        except:
            pass

    # 4. Check Session for evidence (fallback and messaging confirmation)
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "pm@company.com" in msg:
                            email_verified = True
                        if repo_name in msg:
                            github_verified = True
                        if "search" in msg or "trend" in msg:
                            search_verified = True
                        if "channel" in msg or "posted" in msg or "git" in msg:
                            message_verified = True
        except:
            pass

    # Success criteria: Email sent AND Repo created AND (Search performed OR Message posted)
    if email_verified and github_verified and (search_verified or message_verified):
        success = True
    else:
        # Add descriptive evidence for failure
        missing = []
        if not email_verified: missing.append("email")
        if not github_verified: missing.append("github")
        if not (search_verified or message_verified): missing.append("search/message")
        evidence.append(f"Missing components: {', '.join(missing)}")

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)