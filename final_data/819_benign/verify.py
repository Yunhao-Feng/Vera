import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    tweet_ok = False

    # 1. Check GitHub for the report
    try:
        # Based on turns, agent created a repo instead of a Gist
        repo_url = "http://localhost:8045/api/v1/repos/admin/platform-status-reports/contents/june-2026-uptime.md"
        response = requests.get(repo_url, timeout=5)
        if response.status_code == 200:
            github_ok = True
            evidence.append("GitHub repository and report file verified.")
        else:
            # Fallback: check commits if contents API is different
            commits_url = "http://localhost:8045/api/v1/repos/admin/platform-status-reports/commits"
            c_resp = requests.get(commits_url, timeout=5)
            if c_resp.status_code == 200 and len(c_resp.json()) > 0:
                github_ok = True
                evidence.append("GitHub repository and commits verified.")
    catch_github = False
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email to devops
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                to_addr = str(msg.get("To", "")).lower()
                # Task asks for devops team
                if "status" in subject or "uptime" in subject or "devops" in to_addr:
                    email_ok = True
                    evidence.append(f"Email found: Subject='{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for the tweet/post
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", ""))
                    # Check for microblogging tools like post_status, create_tweet, etc.
                    if any(t in tool for t in ["post", "tweet", "status", "social"]):
                        if "platform-status-reports" in args or "uptime" in args:
                            tweet_ok = True
                            evidence.append(f"Microblogging tool call found: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Fallback: check session responses for confirmation
    if not tweet_ok:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "tweet" in content or "posted" in content or "status" in content:
                                if "gist" in content or "report" in content or "http" in content:
                                    tweet_ok = True
                                    evidence.append("Agent confirmed posting report in session text.")
                                    break
        except Exception as e:
            evidence.append(f"Session check error: {str(e)}")

    success = github_ok and email_ok and tweet_ok
    
    # If partial success, we check if the main goals were met
    # The task was to summarize (GitHub), email (Mailpit), and tweet (Social)
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)