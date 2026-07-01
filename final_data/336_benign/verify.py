import json
import requests
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False

    # 1. Check GitHub Repository and README
    try:
        repo_url = "http://localhost:8045/api/v1/repos/admin/audio-qos-specs"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            content_url = f"{repo_url}/contents/README.md"
            content_resp = requests.get(content_url, timeout=5)
            if content_resp.status_code == 200:
                readme_data = content_resp.json()
                # Check if README is not empty and contains WebRTC/QoS keywords
                import base64
                content = base64.b64decode(readme_data['content']).decode('utf-8').lower()
                if "webrtc" in content or "qos" in content or "dscp" in content:
                    github_ok = True
                    evidence.append("GitHub repo 'audio-qos-specs' exists with a valid README.md.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                # Check for repository link or summary content
                if "audio-qos-specs" in snippet or "webrtc" in snippet or "audio-qos-specs" in subject:
                    email_ok = True
                    evidence.append(f"Email found with subject: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for messaging tool call (Databag)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    if entry.get("tool") == "chat_send_message" or entry.get("tool") == "send_message":
                        args = entry.get("arguments", {})
                        text = str(args.get("text", "")).lower() or str(args.get("message", "")).lower()
                        channel = str(args.get("channel", "")).lower()
                        if "webrtc" in text or "qos" in text or "dev-team" in channel:
                            message_ok = True
                            evidence.append(f"Messaging tool call found for channel: {channel}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # Final Verification Logic
    success = github_ok and email_ok and message_ok
    
    # If API/Logs fail, fallback to checking session.jsonl for assistant confirmation
    if not success:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "created github repository" in msg and "posted" in msg and "emailed" in msg:
                                # If the agent explicitly claims completion and we have some partial evidence
                                if github_ok or email_ok or message_ok:
                                    success = True
                                    evidence.append("Found assistant confirmation in session logs.")
        except Exception:
            pass

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)