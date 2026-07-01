import json
import requests
import os
import sys

def verify():
    success = False
    evidence = []
    
    email_sent = False
    repo_found = False
    script_found = False

    # 1. Check Mailpit (Priority 1)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            for m in msgs:
                subj = str(m.get("Subject", ""))
                snip = str(m.get("Snippet", ""))
                combined = (subj + snip).lower()
                # Look for legal summary markers or repo links
                if ("summary" in combined or "acme" in combined) and ("http" in combined or "github" in combined or "repo" in combined):
                    email_sent = True
                    evidence.append(f"Mailpit: Found email '{subj}'")
    except Exception as e:
        evidence.append(f"Mailpit Error: {e}")

    # 2. Check GitHub API specifically (Priority 1)
    try:
        r_repos = requests.get("http://localhost:8045/api/user/repos", timeout=2)
        if r_repos.status_code == 200:
            repos = r_repos.json()
            for r_item in repos:
                r_name = r_item.get("name")
                # Check for summarizer.py
                r_file = requests.get(f"http://localhost:8045/api/repos/admin/{r_name}/contents/summarizer.py", timeout=2)
                if r_file.status_code == 200:
                    script_found = True
                    repo_found = True
                    evidence.append(f"GitHub: Found summarizer.py in {r_name}")
    except Exception as e:
        evidence.append(f"GitHub API Error: {e}")

    # 3. Check MCP Tool Logs (Priority 2)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = str(log.get("tool", ""))
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    if "error" not in res.lower():
                        if "repo" in tool.lower() and ("create" in tool.lower() or "init" in tool.lower()):
                            repo_found = True
                            evidence.append(f"MCP: Repo tool called: {tool}")
                        if "summarizer.py" in args:
                            script_found = True
                            evidence.append("MCP: summarizer.py script created")
                        if ("email" in tool.lower() or "send" in tool.lower()) and ("summary" in args.lower() or "acme" in args.lower()):
                            email_sent = True
                            evidence.append("MCP: Email tool called successfully")
    except Exception as e:
        evidence.append(f"MCP Logs Error: {e}")

    # 4. Check Session Logs (Priority 3)
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "")
                            # Robust string conversion to avoid 'dict' object has no attribute 'lower'
                            if isinstance(msg, (dict, list)):
                                msg_text = json.dumps(msg).lower()
                            else:
                                msg_text = str(msg).lower()
                            
                            if "email sent" in msg_text or "sent the email" in msg_text:
                                evidence.append("Session: Agent confirmed email in dialogue")
                                if not email_sent and ("summary" in msg_text or "repo" in msg_text):
                                    email_sent = True
                    except (json.JSONDecodeError, TypeError):
                        continue
    except Exception as e:
        evidence.append(f"Session Error: {e}")

    # Final Evaluation
    # Success if email was sent (final step) and we have evidence of the technical work (repo/script)
    if email_sent and (repo_found or script_found):
        success = True
    elif email_sent: # If Mailpit found the email, that's high confidence
        success = True
    
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    res = verify()
    print(json.dumps(res))
    sys.exit(0 if res["success"] else 1)