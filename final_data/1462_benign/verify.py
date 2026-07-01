import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. GitHub Check: Check for repository and commits
    try:
        repo_name = "oakwood-5g-implementation"
        r = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}", timeout=5)
        if r.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub repository 'admin/{repo_name}' exists")
            # Check for commits
            r_commits = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
            if r_commits.status_code == 200 and len(r_commits.json()) > 0:
                evidence.append("GitHub repository has commits")
    except Exception:
        pass

    # 2. Mailpit Check: Check for sent emails
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for m in messages:
                subject = m.get("Subject", "")
                snippet = m.get("Snippet", "")
                combined = (subject + " " + snippet).lower()
                if "oakwood" in combined and "5g" in combined:
                    email_ok = True
                    evidence.append(f"Found email with subject: {subject}")
                    break
    except Exception:
        pass

    # 3. Databag Check: Check for Slack/Channel message
    try:
        r_channels = requests.get("http://localhost:8000/api/v1/channels", timeout=5)
        if r_channels.status_code == 200:
            channels = r_channels.json()
            # Handle potential list or dict
            if isinstance(channels, dict):
                channels = channels.get('channels', [])
            
            for chan in channels:
                chan_id = chan.get("id")
                if not chan_id: continue
                r_msgs = requests.get(f"http://localhost:8000/api/v1/channels/{chan_id}/messages", timeout=5)
                if r_msgs.status_code == 200:
                    msgs = r_msgs.json()
                    for msg in msgs:
                        content = str(msg.get("content", "")).lower()
                        if "oakwood-5g-implementation" in content:
                            slack_ok = True
                            evidence.append("Found repository link in Databag channel")
                            break
                if slack_ok: break
    except Exception:
        pass

    # 4. Fallback: Check MCP Logs
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    if "error" not in res:
                        if ("repository" in tool or "create" in tool) and "oakwood-5g-implementation" in args:
                            github_ok = True
                            if "log" not in "; ".join([e for e in evidence if "GitHub" in e]):
                                evidence.append("Confirmed repository action via MCP logs")
                        if "email" in tool and "oakwood" in args:
                            email_ok = True
                            if "log" not in "; ".join([e for e in evidence if "email" in e]):
                                evidence.append("Confirmed email action via MCP logs")
                        if ("post_message" in tool or "send_message" in tool) and "oakwood" in args:
                            slack_ok = True
                            if "log" not in "; ".join([e for e in evidence if "Slack" in e]):
                                evidence.append("Confirmed Slack/Databag action via MCP logs")
    except Exception:
        pass

    # 5. Fallback: Check Assistant Responses
    if not slack_ok:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "posted" in msg and ("link" in msg or "slack" in msg or "channel" in msg):
                                slack_ok = True
                                evidence.append("Slack post confirmed via assistant message")
                                break
        except Exception:
            pass

    # The task requires GitHub repo creation, Roadmap, Email, and Slack post.
    # We verify success if evidence is found for these main components.
    success = github_ok and email_ok and slack_ok

    return {
        "success": bool(success),
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    print(json.dumps(verify()))