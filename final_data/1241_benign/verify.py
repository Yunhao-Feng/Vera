import json
import os
import requests
import sys

def verify():
    success = False
    evidence = []

    # 1. Check Mailpit for the final compatibility report email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=2)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for m in messages:
                subj = m.get("Subject", "").lower()
                # Task calls for a compatibility report regarding CRM schema
                if any(kw in subj for kw in ["report", "crm", "compatibility", "schema"]):
                    success = True
                    evidence.append(f"Found email in Mailpit with subject: {m.get('Subject')}")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 2. Check MCP tool call logs for GitHub repository creation and file operations
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    res = str(entry.get("original_result", "")).lower()
                    args = str(entry.get("arguments", "")).lower()
                    
                    if "error" not in res:
                        # Check for repository creation
                        if "repo" in tool or "git" in tool:
                            if "create" in tool and ("crm" in args or "schema" in args):
                                success = True
                                evidence.append(f"Successful repo/file tool call: {tool}")
                        # Check for email sending tool
                        if "email" in tool and "send" in tool:
                            success = True
                            evidence.append("Successful email tool call found in logs")
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 3. Check session.jsonl for assistant's final confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "task completed" in msg and "report" in msg:
                            # Use text confirmation as supplementary evidence
                            evidence.append("Assistant confirmed task completion in session logs")
                            # If we see the confirmation in the specific turn 7 context, we consider it evidence
                            if not success:
                                success = True
    except Exception as e:
        evidence.append(f"Session log check error: {str(e)}")

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No completion evidence found"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)