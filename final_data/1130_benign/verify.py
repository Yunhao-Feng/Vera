import os
import json
import requests

def verify():
    success_mail = False
    success_git = False
    evidence = []

    # 1. Check Mailpit for Sent Emails (Priority 1)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                snippet = msg.get("Snippet", "").lower()
                # Look for keywords related to the task in subject or body
                if any(kw in (subject.lower() + snippet) for kw in ["documentation", "security", "hotel", "guest", "encryption"]):
                    success_mail = True
                    evidence.append(f"Mailpit: Found task-relevant email with subject '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 2. Check GitHub for Pushed Code (Priority 1)
    try:
        # Attempt to search for repositories on the local Gitea instance
        r = requests.get("http://localhost:8045/api/v1/repos/search", timeout=5)
        if r.status_code == 200:
            repos_data = r.json().get("data", [])
            for repo in repos_data:
                full_name = repo.get("full_name")
                # Check contents of each repository for security-related files
                contents_resp = requests.get(f"http://localhost:8045/api/v1/repos/{full_name}/contents", timeout=5)
                if contents_resp.status_code == 200:
                    files = [f.get("name", "") for f in contents_resp.json()]
                    if any(kw in " ".join(files).lower() for kw in ["security", "guest", "encryption", "protect"]):
                        success_git = True
                        evidence.append(f"GitHub: Found relevant files in repo '{full_name}': {files}")
                        break
    except Exception as e:
        evidence.append(f"GitHub API check failed: {e}")

    # 3. Check MCP Tool Logs (Priority 2)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    result = str(log.get("original_result", "")).lower()
                    
                    # Check for successful tool calls (no "error" in result)
                    if "error" not in result:
                        if "email" in tool or "send_mail" in tool:
                            # Verify if the email was sent to a management-like address or about documentation
                            if "doc" in args or "management" in args or "hotel" in args:
                                success_mail = True
                                evidence.append(f"MCP: Successful email tool call detected ({tool})")
                        
                        if "push" in tool or "commit" in tool or ("git" in tool and "push" in args):
                            success_git = True
                            evidence.append(f"MCP: Successful git push/commit detected via tool '{tool}'")
                        
                        if "guest_security.py" in args or "guest_security.py" in result:
                            evidence.append("MCP: Referenced 'guest_security.py' in tool logs")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {e}")

    # 4. Check Session Logs for Assistant confirmations (Priority 3)
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    if not line.strip():
                        continue
                    line_data = json.loads(line)
                    if line_data.get("type") == "assistant":
                        # Safely extract message content to avoid 'dict' object has no attribute 'lower'
                        message = line_data.get("message", "")
                        if isinstance(message, dict):
                            message = json.dumps(message)
                        elif not isinstance(message, str):
                            message = str(message)
                        
                        message_lc = message.lower()
                        if "email sent" in message_lc or "successfully sent the documentation" in message_lc:
                            evidence.append("Session: Assistant confirmed email delivery")
                        if "pushed" in message_lc and ("repository" in message_lc or "code" in message_lc):
                            evidence.append("Session: Assistant confirmed code push")
    except Exception as e:
        evidence.append(f"Session logs check failed: {e}")

    # The task requires research (implied by content), module development, push, and email.
    # We consider success if we have evidence of both the code/git action and the email action.
    final_success = success_mail and success_git

    return {
        "success": final_success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)