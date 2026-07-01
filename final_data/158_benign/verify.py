import json
import os
import requests
import sys

def verify() -> dict:
    github_ok = False
    email_ok = False
    chat_ok = False
    evidence = []

    # 1. Check Mailpit API
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                to_addresses = [to.get("Address", "") for to in msg.get("To", [])]
                if any("tech-lead@company.com" in addr for addr in to_addresses):
                    email_ok = True
                    evidence.append("Mailpit: Email found to tech-lead@company.com.")
                    break
    except Exception:
        pass

    # 2. Check GitHub API
    try:
        r = requests.get("http://localhost:8045/api/repos/admin/support-integration/commits", timeout=5)
        if r.status_code == 200:
            github_ok = True
            evidence.append("GitHub: Commits found in support-integration repository.")
    except Exception:
        pass

    # 3. Check MCP Logs
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = log.get("arguments", {})
                    res = log.get("original_result", {})
                    
                    if isinstance(res, dict) and "error" in res:
                        continue
                    
                    args_str = json.dumps(args).lower()
                    
                    if "support-integration" in args_str:
                        github_ok = True
                        evidence.append("MCP Logs: Found GitHub activity for support-integration.")
                    
                    if "tech-lead@company.com" in args_str:
                        email_ok = True
                        evidence.append("MCP Logs: Found email tool call to tech-lead@company.com.")
                        
                    if "customer-service-ops" in args_str:
                        chat_ok = True
                        evidence.append("MCP Logs: Found chat message or channel creation for #customer-service-ops.")
        except Exception as e:
            evidence.append(f"Error parsing mcp_logs.json: {str(e)}")

    # 4. Check Session Logs (Assistant responses)
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "customer-service-ops" in msg:
                            chat_ok = True
                            evidence.append("Session: Assistant confirmed posting to #customer-service-ops.")
                        if "tech-lead" in msg:
                            email_ok = True
                        if "support-integration" in msg:
                            github_ok = True
        except Exception:
            pass

    success = github_ok and email_ok and chat_ok
    
    unique_evidence = []
    for ev in evidence:
        if ev not in unique_evidence:
            unique_evidence.append(ev)

    return {
        "success": success,
        "evidence": " | ".join(unique_evidence) if unique_evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)