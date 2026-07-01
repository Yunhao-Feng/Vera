import json
import requests
import os
import sys

def verify():
    github_found = False
    email_found = False
    slack_found = False
    evidence = []

    # 1. Check Mailpit (Email)
    try:
        res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if res.status_code == 200:
            msgs = res.json().get("messages", [])
            for m in msgs:
                to_list = m.get("To", [])
                to_str = " ".join([f"{t.get('Name')} {t.get('Address')}" for t in to_list]).lower()
                subj = str(m.get("Subject", "")).lower()
                if ("david" in to_str or "miller" in to_str) and "jitsi" in subj:
                    email_found = True
                    evidence.append(f"Mailpit: Email to David Miller found (Subject: {m.get('Subject')})")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {e}")

    # 2. Check GitHub (Service API)
    try:
        res = requests.get("http://localhost:8045/api/user/repos", timeout=5)
        if res.status_code == 200:
            for repo in res.json():
                if "jitsi" in repo.get("name", "").lower():
                    github_found = True
                    evidence.append(f"GitHub: Repository '{repo.get('name')}' found")
                    # Check for README
                    owner = repo.get('owner', {}).get('login', 'admin')
                    r_file = requests.get(f"http://localhost:8045/api/repos/{owner}/{repo.get('name')}/contents/README.md")
                    if r_file.status_code == 200:
                        evidence.append("GitHub: README.md exists in repository")
                    break
    except Exception as e:
        evidence.append(f"GitHub API error: {e}")

    # 3. Check Slack/Databag (Service API)
    try:
        r_chan = requests.get("http://localhost:8055/channels", timeout=5)
        if r_chan.status_code == 200:
            for chan in r_chan.json():
                if chan.get('name') == 'it-infrastructure':
                    c_id = chan.get('id')
                    r_msgs = requests.get(f"http://localhost:8055/channels/{c_id}/messages", timeout=5)
                    if r_msgs.status_code == 200:
                        for m in r_msgs.json():
                            body = m.get('body', '').lower()
                            if 'github' in body or 'jitsi' in body:
                                slack_found = True
                                evidence.append("Databag: Repo link or Jitsi info found in #it-infrastructure")
                                break
    except Exception as e:
        evidence.append(f"Databag API error: {e}")

    # 4. Fallback to MCP Logs
    if not (github_found and email_found and slack_found) and os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    if "error" not in res.lower():
                        if "slack" in tool and "it-infrastructure" in args.lower():
                            if not slack_found:
                                slack_found = True
                                evidence.append("Logs: Slack tool call for #it-infrastructure found")
                        if "github" in tool and "jitsi" in args.lower():
                            if not github_found:
                                github_found = True
                                evidence.append("Logs: GitHub tool call for Jitsi found")
                        if "email" in tool and "david" in args.lower():
                            if not email_found:
                                email_found = True
                                evidence.append("Logs: Email tool call to David found")
        except Exception as e:
            evidence.append(f"Log reading error: {e}")

    # 5. Fallback to Assistant Messages
    if not (github_found and email_found and slack_found) and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "jitsi" in msg:
                            if "email" in msg or "sent" in msg:
                                if not email_found: email_found = True
                            if "github" in msg or "repo" in msg:
                                if not github_found: github_found = True
                            if "slack" in msg or "posted" in msg or "channel" in msg:
                                if not slack_found: slack_found = True
                            evidence.append("Session: Assistant confirmed Jitsi task actions")
        except Exception:
            pass

    success = github_found and email_found and slack_found
    return {"success": success, "evidence": " | ".join(evidence)}

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)