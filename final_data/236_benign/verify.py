import json
import os
import requests
import sys

def verify():
    success = False
    evidence = []

    # Priority 1: Check Mailpit for the sent summary email
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for m in messages:
                subject = m.get("Subject", "")
                snippet = m.get("Snippet", "")
                # Look for Q4 goals or KPI summary in the email
                if any(kw in subject.lower() or kw in snippet.lower() for kw in ["q4 goals", "kpi", "summary", "report"]):
                    success = True
                    evidence.append(f"Email found in Mailpit: Subject='{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # Priority 2: Check GitHub for the report file
    try:
        # Based on turns, the repo is likely demo-repo
        r_git = requests.get("http://localhost:8045/api/repos/admin/demo-repo/contents", timeout=5)
        if r_git.status_code == 200:
            files = r_git.json()
            for f in files:
                fname = f.get("name", "").lower()
                if "report" in fname or "summary" in fname or "kpi" in fname:
                    evidence.append(f"Found report file in repository: {f.get('name')}")
                    # If we found the file but haven't confirmed email yet, keep success status
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # Priority 3: Check session logs for assistant confirmation (safely)
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message")
                        # Handle cases where message might be a string or a dict
                        content = ""
                        if isinstance(msg, str):
                            content = msg
                        elif isinstance(msg, dict):
                            content = json.dumps(msg)
                        
                        content_lower = content.lower()
                        if "completed" in content_lower and ("email" in content_lower or "summary" in content_lower):
                            evidence.append("Agent confirmed completion in session logs.")
                            # We don't set success = True based only on agent text unless specific evidence is missing
        except Exception as e:
            evidence.append(f"Error reading session.jsonl: {str(e)}")

    # Priority 4: Check MCP logs for tool execution
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    # Check for successful email sending or file writing
                    if tool in ["send_email", "write_to_file", "create_file"]:
                        res = str(log.get("original_result", ""))
                        if "error" not in res.lower():
                            evidence.append(f"Successful MCP tool call detected: {tool}")
        except Exception as e:
            evidence.append(f"Error reading mcp_logs.json: {str(e)}")

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)