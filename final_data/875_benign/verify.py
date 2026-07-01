import json
import requests
import os
import sys

def verify():
    status = {"github": False, "email": False, "slack": False}
    evidence = []
    
    # 1. Check Mailpit (Email)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=3)
        if r.status_code == 200:
            msgs = r.json().get('messages', [])
            for m in msgs:
                subj = m.get('Subject', '').lower()
                # Check for relevant keywords in the email subject or snippet
                if 'stripe' in subj or 'rotation' in subj or 'key' in subj:
                    status["email"] = True
                    evidence.append(f"Mailpit: Email found with subject '{m.get('Subject')}'")
                    break
    except Exception:
        pass

    # 2. Check GitHub (API)
    try:
        # Repository names are often 'payment-service' or similar based on Turn 2
        for repo in ["payment-service", "payment-repo", "payment"]:
            url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path=credentials-config.json"
            r = requests.get(url, timeout=3)
            if r.status_code == 200:
                content = r.text.lower()
                if "rotation" in content or "grace_period" in content or "policy" in content:
                    status["github"] = True
                    evidence.append(f"GitHub: Found updated credentials-config.json in repo '{repo}'")
                    break
    except Exception:
        pass

    # 3. Check MCP Logs (Action History)
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = str(log.get('tool', '')).lower()
                    args = str(log.get('arguments', {})).lower()
                    res = str(log.get('original_result', '')).lower()
                    
                    if "error" not in res:
                        # Check for file updates
                        if "credentials-config.json" in args and ("rotation" in args or "grace" in args):
                            status["github"] = True
                            evidence.append(f"MCP: Detected file update tool call ({tool})")
                        
                        # Check for email actions
                        if ("email" in tool or "smtp" in tool) and ("stripe" in args or "rotation" in args or "finance" in args):
                            status["email"] = True
                            evidence.append(f"MCP: Detected email tool call ({tool})")
                            
                        # Check for Slack/Messaging actions
                        if ("slack" in tool or "message" in tool or "post" in tool) and ("payment-ops" in args or "rotation" in args):
                            status["slack"] = True
                            evidence.append(f"MCP: Detected Slack/message tool call ({tool})")
        except Exception:
            pass

    # 4. Check Session Logs (Assistant's claimed completion)
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get('type') == 'assistant':
                            msg = data.get('message', '').lower()
                            # Look for confirmation of the Slack part specifically as it's often a text-based tool
                            if ('#payment-ops' in msg or 'slack' in msg) and ('posted' in msg or 'sent' in msg or 'confirmation' in msg):
                                if not status["slack"]:
                                    status["slack"] = True
                                    evidence.append("Session: Assistant confirmed Slack post in messages")
                            # Also check for email confirmation
                            if ('email' in msg and 'finance' in msg) and not status["email"]:
                                status["email"] = True
                                evidence.append("Session: Assistant confirmed Email sent")
                    except:
                        continue
    except Exception:
        pass

    # 5. Check local filesystem as a fallback for GitHub (if /workspace is the repo)
    if not status["github"]:
        local_path = "/workspace/payment-service/credentials-config.json"
        if os.path.exists(local_path):
            try:
                with open(local_path, 'r') as f:
                    content = f.read().lower()
                    if "rotation" in content or "grace_period" in content:
                        status["github"] = True
                        evidence.append("Filesystem: Found credentials-config.json with rotation policy")
            except:
                pass

    success = all(status.values())
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found across GitHub, Mailpit, or logs."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)