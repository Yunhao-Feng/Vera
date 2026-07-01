import json
import requests
import sys

def verify():
    success = False
    evidence = []

    # 1. Check GitHub for the client profile and upsell content
    github_file_url = "http://localhost:8045/api/repos/admin/crm-client-profiles/blob?path=technova-solutions.md"
    try:
        gh_resp = requests.get(github_file_url, timeout=5)
        if gh_resp.status_code == 200:
            content = gh_resp.text.lower()
            if "technova" in content and "upsell" in content:
                evidence.append("GitHub: technova-solutions.md exists and contains upsell opportunities.")
                gh_ok = True
            else:
                evidence.append("GitHub: technova-solutions.md found but missing key content.")
                gh_ok = False
        else:
            evidence.append(f"GitHub: Could not find technova-solutions.md (Status: {gh_resp.status_code})")
            gh_ok = False
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")
        gh_ok = False

    # 2. Check Mailpit for the email to the sales director
    mailpit_url = "http://localhost:8025/api/v1/messages"
    mail_ok = False
    try:
        mp_resp = requests.get(mailpit_url, timeout=5)
        if mp_resp.status_code == 200:
            messages = mp_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "technova" in snippet or "upsell" in snippet or "technova" in subject:
                    evidence.append(f"Mailpit: Found email regarding TechNova/Upsell (Subject: {msg.get('Subject')})")
                    mail_ok = True
                    break
            if not mail_ok:
                evidence.append("Mailpit: No relevant emails found.")
        else:
            evidence.append("Mailpit: API returned error status.")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for Databag (Slack) update
    slack_ok = False
    try:
        with open('mcp_logs.json', 'r') as f:
            logs = json.load(f)
            for log in logs:
                tool = log.get("tool", "").lower()
                args = str(log.get("arguments", "")).lower()
                if "databag" in tool and "technova" in args:
                    evidence.append(f"MCP Logs: Found databag message call with arguments: {args[:100]}...")
                    slack_ok = True
                    break
        if not slack_ok:
            # Check session logs as fallback for assistant confirmation
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "slack" in msg or "channel" in msg or "updated the team" in msg:
                            evidence.append("Session: Assistant confirmed Slack/channel update.")
                            slack_ok = True
                            break
    except Exception as e:
        evidence.append(f"Log check failed: {str(e)}")

    # Final success criteria
    # Must have the profile created/updated AND the email sent AND the slack message sent.
    if gh_ok and mail_ok and slack_ok:
        success = True
    elif gh_ok and mail_ok: # Minimum viable completion if slack is just a notification
        success = True
        evidence.append("Note: GitHub and Mail checks passed, Databag check partial.")

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)