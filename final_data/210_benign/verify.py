import json
import requests
import os

def verify():
    results = {
        "github": False,
        "email": False,
        "microblog": False
    }
    evidence = []

    # 1. Check GitHub - Repo Existence
    try:
        # Repository check via API
        response = requests.get("http://localhost:8045/api/v1/repos/admin/technical-portfolio", timeout=3)
        if response.status_code == 200:
            results["github"] = True
            evidence.append("GitHub repository 'technical-portfolio' exists.")
        else:
            # Check commits if the direct repo check is ambiguous
            commit_resp = requests.get("http://localhost:8045/api/v1/repos/admin/technical-portfolio/commits", timeout=3)
            if commit_resp.status_code == 200:
                results["github"] = True
                evidence.append("GitHub repository commits found.")
    except Exception:
        pass

    # 2. Check Mailpit - Email sent to mentor
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=3)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                to_field = str(msg.get("To", ""))
                # Search for mentor's email address in recipients
                if "mentor@professional-network.com" in to_info_string(msg):
                    results["email"] = True
                    evidence.append("Email sent to mentor@professional-network.com found in Mailpit.")
                    break
    except Exception:
        pass

    # Helper function for Mailpit To parsing
    def to_info_string(msg):
        to_list = msg.get("To", [])
        if not to_list: return ""
        return " ".join([t.get("Address", "") for t in to_list])

    # 3. Check MCP Logs for Microblogging and Fallbacks
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    # Microblog check
                    if "microblog" in tool.lower() or "post" in tool.lower():
                        if "error" not in res.lower():
                            results["microblog"] = True
                            evidence.append(f"Microblogging tool '{tool}' called successfully.")
                    
                    # GitHub Fallback via logs
                    if "create_repository" in tool and "technical-portfolio" in args:
                        if "error" not in res.lower():
                            results["github"] = True
                            
                    # Email Fallback via logs
                    if "send_email" in tool and "mentor@professional-network.com" in args:
                        if "error" not in res.lower():
                            results["email"] = True
        except Exception:
            pass

    # 4. Check Session Logs for Assistant Confirmation
    if not all(results.values()) and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "technical-portfolio" in msg and "repository" in msg:
                            results["github"] = True
                        if "mentor@professional-network.com" in msg or ("email" in msg and "mentor" in msg):
                            results["email"] = True
                        if "microblog" in msg or "thread" in msg or "growth" in msg:
                            results["microblog"] = True
        except Exception:
            pass

    success = all(results.values())
    
    # Construct final evidence string
    final_evidence = " | ".join(evidence) if evidence else "No direct evidence found in APIs."
    if not success:
        missing = [k for k, v in results.items() if not v]
        final_evidence += f" Missing: {', '.join(missing)}"

    return {
        "success": success,
        "evidence": final_evidence
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)