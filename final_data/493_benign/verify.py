import requests
import json
import os

def verify():
    evidence = []
    github_verified = False
    email_verified = False
    message_verified = False

    # 1. Check GitHub (Priority 1)
    # Task: Summary of events in a new GitHub repository
    try:
        repo = "charity-fundraiser-2024"
        # Check commits to verify repo existence and activity
        commits_url = f"http://localhost:8045/api/repos/admin/{repo}/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200:
            # Check summary.md content
            blob_url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path=summary.md"
            r_blob = requests.get(blob_url, timeout=5)
            if r_blob.status_code == 200 and ("Harmony" in r_blob.text or "Fundraiser" in r_blob.text):
                github_verified = True
                evidence.append(f"GitHub: Repo '{repo}' and 'summary.md' verified.")
    except Exception as e:
        evidence.append(f"GitHub Error: {str(e)}")

    # 2. Check Mailpit (Priority 1)
    # Task: Email the fundraising coordinator (gala@harmonyprogram.org) the link
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for m in messages:
                to_field = str(m.get("To", ""))
                subject = str(m.get("Subject", ""))
                snippet = str(m.get("Snippet", ""))
                if "gala@harmonyprogram.org" in to_field or "Harmony" in subject or "fundraiser" in subject.lower():
                    if "github.com" in snippet.lower() or "http" in snippet.lower():
                        email_verified = True
                        evidence.append(f"Email: Verified email to {to_field} with link.")
                        break
    except Exception as e:
        evidence.append(f"Mailpit Error: {str(e)}")

    # 3. Check Databag/Messaging (Priority 2 & 3)
    # Task: Post a message to the community group channel with the fundraiser banner image
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = json.dumps(log.get("arguments", {}))
                    res = str(log.get("original_result", ""))
                    # Check for messaging tools (e.g., send_channel_message)
                    if ("message" in tool or "post" in tool) and "error" not in res.lower():
                        if "harmony" in args.lower() or "fundraiser" in args.lower():
                            message_verified = True
                            evidence.append(f"Messaging: Tool call '{tool}' found for fundraiser.")
                            break
                            
        # Fallback to assistant responses (Priority 3)
        if not message_verified and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "posted" in msg and "channel" in msg and ("announcement" in msg or "fundraiser" in msg):
                            message_verified = True
                            evidence.append("Messaging: Confirmed via assistant message.")
                            break
    except Exception as e:
        evidence.append(f"Messaging Check Error: {str(e)}")

    success = github_verified and email_verified and message_verified
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)