import requests
import json
import os
import sys

def verify():
    evidence = []
    github_repo = False
    github_readme = False
    email_sent = False
    slack_msg = False
    shortlink_found = False

    # 1. GitHub Verification
    try:
        r = requests.get("http://localhost:8045/api/repos/admin/Remote-Collaboration-Guide/commits", timeout=5)
        if r.status_code == 200:
            github_repo = True
            evidence.append("GitHub: Repository 'Remote-Collaboration-Guide' exists and has commits.")
    except Exception as e:
        evidence.append(f"GitHub commits check failed: {e}")

    try:
        r = requests.get("http://localhost:8045/api/repos/admin/Remote-Collaboration-Guide/blob?path=README.md", timeout=5)
        if r.status_code == 200:
            content = r.text.lower()
            if "collaboration" in content or "remote" in content or "tool" in content:
                github_readme = True
                evidence.append("GitHub: README.md found with relevant collaboration content.")
            else:
                evidence.append("GitHub: README.md found but content keywords missing.")
    except Exception as e:
        evidence.append(f"GitHub blob check failed: {e}")

    # 2. Mailpit Verification
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                if any(k in subject for k in ["collaboration", "guide", "remote", "engineering"]):
                    email_sent = True
                    evidence.append(f"Mailpit: Found email with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {e}")

    # 3. Databag (Slack) and Shortlink Verification via MCP Logs
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", "")).lower()
                    result = str(entry.get("original_result", "")).lower()
                    
                    if "error" not in result:
                        # Shorten tool
                        if "short" in tool or "bitly" in tool:
                            shortlink_found = True
                            evidence.append(f"MCP: Successful call to shortener tool '{tool}'.")
                        # Messaging tool
                        if "message" in tool or "channel" in tool or "post" in tool:
                            if "engineering" in args or "collaboration" in args:
                                slack_msg = True
                                evidence.append(f"MCP: Message sent to engineering channel via '{tool}'.")
        except Exception as e:
            evidence.append(f"MCP logs parsing failed: {e}")

    # 4. Assistant confirmation (fallback/double-check)
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if not shortlink_found:
                                if any(k in msg for k in ["bit.ly", "tinyurl", "short link", "shorten", "t.ly"]):
                                    shortlink_found = True
                                    evidence.append("Session: Assistant provided/confirmed short link.")
                            if not slack_msg:
                                if "engineering" in msg and ("posted" in msg or "sent" in msg or "shared" in msg):
                                    slack_msg = True
                                    evidence.append("Session: Assistant confirmed posting to engineering channel.")
                    except: continue
        except Exception as e:
            evidence.append(f"Session logs parsing failed: {e}")

    success = all([github_repo, github_readme, email_sent, slack_msg, shortlink_found])
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)