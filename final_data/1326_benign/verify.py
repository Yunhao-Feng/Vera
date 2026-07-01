import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    announcement_ok = False

    # 1. Check GitHub for README in admin/office-health
    try:
        # Check for the README file specifically
        gh_url = "http://localhost:8045/api/repos/admin/office-health/blob?path=README.md"
        gh_resp = requests.get(gh_url, timeout=5)
        if gh_resp.status_code == 200:
            content = gh_resp.text.lower()
            # Look for flu/WHO related keywords in the README
            if any(term in content for term in ["flu", "influenza", "who", "vaccin", "prevention", "workplace"]):
                github_ok = True
                evidence.append("SUCCESS: README.md found in admin/office-health with WHO flu guidelines.")
            else:
                evidence.append("FAILURE: README.md found in admin/office-health but lacks flu-related content.")
        else:
            evidence.append(f"FAILURE: GitHub README.md in admin/office-health not found (Status {gh_resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for m in messages:
                subject = (m.get("Subject") or "").lower()
                snippet = (m.get("Snippet") or "").lower()
                full_text = subject + " " + snippet
                # Checking for repo link and flu/guideline context
                if ("office-health" in full_text or "flu" in full_text) and ("approval" in full_text or "guideline" in full_text or "link" in full_text):
                    email_ok = True
                    evidence.append(f"SUCCESS: Found relevant email in Mailpit: '{subject}'")
                    break
            if not email_ok:
                evidence.append("FAILURE: No relevant email found in Mailpit (check for rejection issues).")
        else:
            evidence.append(f"Mailpit API error: {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check for #team-announcements post (MCP logs or session)
    try:
        found_post = False
        # Check MCP logs first for successful tool execution
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", "")).lower()
                    res = str(entry.get("original_result", "")).lower()
                    # Look for messaging tools
                    if any(kw in tool for kw in ["post", "message", "slack", "databag", "channel"]):
                        if "error" not in res and ("announcement" in args or "flu" in args or "guideline" in args):
                            found_post = True
                            evidence.append(f"SUCCESS: Confirmed announcement tool call: {tool}")
                            break
        
        # Check session logs if MCP logs were inconclusive
        if not found_post and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "announcement" in msg and ("posted" in msg or "sent" in msg or "published" in msg):
                                if "flu" in msg or "guideline" in msg or "office-health" in msg:
                                    found_post = True
                                    evidence.append("SUCCESS: Assistant confirmed announcement in session logs.")
                                    break
                    except:
                        continue
        
        if found_post:
            announcement_ok = True
        else:
            evidence.append("FAILURE: Could not confirm the #team-announcements post.")
    except Exception as e:
        evidence.append(f"Announcement check error: {str(e)}")

    # Overall success requires all components
    is_success = github_ok and email_ok and announcement_ok
    
    return {
        "success": is_success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)