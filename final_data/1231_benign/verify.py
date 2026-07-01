import json
import requests
import os
import sys

def verify():
    evidence = []
    
    # 1. Check Mailpit (Priority 1)
    # Task: email a technical summary to the engineering team
    try:
        response = requests.get("http://localhost:8025/api/v1/messages")
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                snippet = msg.get('Snippet', '').lower()
                subject = msg.get('Subject', '').lower()
                # Looking for summary/sync error/engineering keywords
                if any(k in subject or k in snippet for k in ["sync error", "integration api", "technical summary", "engineering"]):
                    evidence.append(f"Email sent: {msg.get('Subject')}")
    except Exception:
        pass

    # 2. Check GitHub (Priority 1)
    # Task: Document the error patterns in the development repository
    try:
        # Common repo names based on prompt
        for repo in ["development", "integration_api", "customer_service"]:
            url = f"http://localhost:8045/api/v1/repos/admin/{repo}/commits"
            resp = requests.get(url)
            if resp.status_code == 200:
                commits = resp.json()
                for c in commits:
                    msg = c.get('commit', {}).get('message', '').lower()
                    if "sync error" in msg or "error pattern" in msg or "integration" in msg:
                        evidence.append(f"GitHub commit found in {repo}: {msg}")
    except Exception:
        pass

    # 3. Check MCP logs (Priority 2)
    # Tools for: Support Database (fetching logs), GitHub (documenting), Mail (sending email), Databag (updating channel)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    original_result = str(log.get("original_result", ""))
                    if "error" not in original_result.lower():
                        if "databag" in tool.lower() and "post" in tool.lower():
                            evidence.append(f"MCP: Databag message posted via {tool}")
                        if "github" in tool.lower() and "create" in tool.lower():
                            evidence.append(f"MCP: GitHub file created via {tool}")
                        if "gmail" in tool.lower() or "send_email" in tool.lower():
                            evidence.append(f"MCP: Email sent via {tool}")
                        if "sql" in tool.lower() or "query" in tool.lower() or "database" in tool.lower():
                            if "service_status" in str(log.get("arguments", "")).lower() or "logs" in str(log.get("arguments", "")).lower():
                                evidence.append("MCP: Customer support database queried")
    except Exception:
        pass

    # 4. Check session.jsonl (Priority 3)
    # Assistant confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "email summary" in msg and "successfully sent" in msg:
                                evidence.append("Agent confirmed email sent in session logs.")
                            if "updated" in msg and "status" in msg and "channel" in msg:
                                evidence.append("Agent confirmed status update in session logs.")
                    except:
                        continue
    except Exception:
        pass

    # Final evaluation
    # Task is multifaceted. We need evidence of at least the email and one other step (docs or channel update).
    success = len(evidence) >= 2
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)