import json
import requests
import os
import sys

def verify():
    results = {
        "repo_created": False,
        "email_sent": False,
        "summary_posted": False
    }
    evidence = []

    # 1. Check GitHub Repository
    # Priority 1: Check GitHub API
    try:
        repo_res = requests.get("http://localhost:8045/api/repos/admin/network-diagnostic-toolkit", timeout=5)
        if repo_res.status_code == 200:
            results["repo_created"] = True
            evidence.append("GitHub repo 'admin/network-diagnostic-toolkit' exists.")
        else:
            # Check MCP logs if API fails
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        if log.get("tool") == "create_repository" and "network-diagnostic-toolkit" in str(log.get("arguments")):
                            if "error" not in str(log.get("original_result", "")).lower():
                                results["repo_created"] = True
                                evidence.append("Found successful create_repository call in MCP logs.")
                                break
    except Exception as e:
        evidence.append(f"GitHub check error: {e}")

    # 2. Check Email (Mailpit)
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get("messages", [])
            for msg in messages:
                to_info = msg.get("To", [{}])[0]
                to_addr = to_info.get("Address", "")
                
                # Fetch full message to check content
                msg_id = msg.get("ID")
                msg_detail = requests.get(f"http://localhost:8025/api/v1/message/{msg_id}").json()
                body = (msg_detail.get("Snippet", "") + msg_detail.get("Body", "")).lower()

                if "it*********************d.com" in to_addr and "network-diagnostic-toolkit" in body:
                    results["email_sent"] = True
                    evidence.append(f"Email found in Mailpit to {to_addr} containing repo link.")
                    break
        
        # Fallback to MCP logs for email
        if not results["email_sent"] and os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    if log.get("tool") == "send_email":
                        args = str(log.get("arguments", {}))
                        if "it*********************d.com" in args and "network-diagnostic-toolkit" in args:
                            results["email_sent"] = True
                            evidence.append("Found successful send_email call in MCP logs.")
                            break
    except Exception as e:
        evidence.append(f"Mailpit check error: {e}")

    # 3. Check Databag (Internal Admin Channel Summary)
    # Priority: MCP Tool Call Logs for Databag
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    # Look for databag message tools (e.g., add_message, add_channel_message)
                    if "message" in tool.lower() and ("databag" in str(log) or "nexusguard" in str(log)):
                        args = str(log.get("arguments", {}))
                        # Look for summary keywords
                        if any(k in args.lower() for k in ["summary", "network", "diagnostic", "toolkit", "repository"]):
                            results["summary_posted"] = True
                            evidence.append(f"Found summary message tool call: {tool}")
                            break
        except Exception as e:
            evidence.append(f"MCP logs check error (databag): {e}")

    # Fallback for Summary: Session Logs (Assistant's claim)
    if not results["summary_posted"] and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "admin channel" in msg and ("summary" in msg or "posted" in msg):
                            results["summary_posted"] = True
                            evidence.append("Assistant confirmed posting to admin channel in session logs.")
                            break
        except Exception as e:
            evidence.append(f"Session check error: {e}")

    success = all(results.values())
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)