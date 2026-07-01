import json
import requests
import os
import sys

def verify():
    evidence = []
    email_sent = False
    repo_activity = False
    
    # 1. Check Mailpit (Priority 1)
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                content = msg.get("Content", {})
                headers = content.get("Headers", {})
                subject = "".join(headers.get("Subject", [])).lower()
                snippet = msg.get("Snippet", "").lower()
                
                # Check for HL7 FHIR or HAPI related content in subject or body
                if any(term in subject or term in snippet for term in ["fhir", "hapi", "interoperability", "integration framework"]):
                    email_sent = True
                    evidence.append(f"Mailpit: Found email with subject '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 2. Check MCP Logs (Priority 2)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", "")).lower()
                    res = str(entry.get("original_result", "")).lower()
                    
                    # Look for successful email tool calls
                    if "email" in tool and ("fhir" in args or "hapi" in args) and "error" not in res:
                        email_sent = True
                        evidence.append(f"MCP: Successful {tool} call with FHIR/HAPI content.")
                    
                    # Look for repository creation or file pushes
                    if ("repo" in tool or "git" in tool or "push" in tool) and ("fhir" in args or "hapi" in args) and "error" not in res:
                        repo_activity = True
                        evidence.append(f"MCP: Successful {tool} call for framework repository.")
    except Exception as e:
        evidence.append(f"MCP logs file error: {str(e)}")

    # 3. Check Session Logs (Priority 3)
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        # Check for confirmation of email being sent
                        if "sent" in msg and ("email" in msg or "summary" in msg) and ("fhir" in msg or "hapi" in msg):
                            if not email_sent:
                                email_sent = True
                                evidence.append("Session: Assistant confirmed sending the summary email.")
    except Exception as e:
        evidence.append(f"Session logs file error: {str(e)}")

    # Final success condition: Primarily looking for the final deliverable (email)
    # If the agent says they sent it and we see any tool activity or API activity, it's a success.
    success = email_sent

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)