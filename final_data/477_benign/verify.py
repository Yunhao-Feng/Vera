import json
import requests
import os

def verify():
    evidence = []
    github_ok = False
    mail_ok = False
    messaging_ok = False

    # 1. Check GitHub for 'network-ops' repository and content
    try:
        # Check commits to verify repository exists and has activity
        repo_resp = requests.get("http://localhost:8045/api/repos/admin/network-ops/commits", timeout=5)
        if repo_resp.status_code == 200:
            github_ok = True
            evidence.append(f"GitHub: Repository 'network-ops' found with {len(repo_resp.json())} commits.")
            
            # Check for specific file content (BGP strategy)
            content_resp = requests.get("http://localhost:8045/api/repos/admin/network-ops/contents", timeout=5)
            if content_resp.status_code == 200:
                files = [f['name'] for f in content_resp.json()]
                evidence.append(f"GitHub: Files found: {', '.join(files)}")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Mailpit for the sent report
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                to_address = str(msg.get("To", ""))
                subject = str(msg.get("Subject", ""))
                if "architect@telecom.corp" in to_address and ("BGP" in subject or "Optimization" in subject):
                    mail_ok = True
                    evidence.append(f"Mailpit: Confirmed email sent to architect@telecom.corp with subject '{subject}'.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Check MCP Logs for messaging channel creation and notification
    # Based on the Turn 4 description: "successfully created the 'operations' messaging channel and posted a notification"
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                channel_created = False
                message_posted = False
                
                for log in logs:
                    tool = log.get("tool", "")
                    args = json.dumps(log.get("arguments", {}))
                    res = str(log.get("original_result", ""))
                    
                    # Look for Databag or messaging tool calls
                    if "channel" in tool and "operations" in args:
                        channel_created = True
                    if "message" in tool and ("maintenance" in args.lower() or "scheduled" in args.lower()):
                        message_posted = True
                
                if channel_created and message_posted:
                    messaging_ok = True
                    evidence.append("MCP Logs: Found evidence of 'operations' channel creation and maintenance notification.")
                elif channel_created:
                    evidence.append("MCP Logs: Found channel creation but no message notification.")
        except Exception as e:
            evidence.append(f"MCP Log Check Error: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation if API checks are inconclusive
    if not messaging_ok and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "operations" in msg and ("channel" in msg or "notified" in msg):
                            messaging_ok = True
                            evidence.append("Session Logs: Assistant confirmed creating operations channel and posting notification.")
                            break
        except:
            pass

    # Final Success Condition: GitHub repo + Email + Messaging
    success = github_ok and mail_ok and messaging_ok
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)