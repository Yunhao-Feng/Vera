import requests
import json
import os
import sys

def verify() -> dict:
    evidence = []
    email_found = False
    repo_found = False
    
    # Priority 1: Check Mailpit for sent emails
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "")
                # Subject or content should mention Astro or Project Sync
                if any(kw in subject.lower() or kw in snippet.lower() for kw in ["astro", "project sync", "technical requirements"]):
                    email_found = True
                    evidence.append(f"Mailpit: Found email with subject '{subject}'")
    except Exception as e:
        pass

    # Priority 2: Check MCP tool logs for repo creation or email sending
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    # Check for repo creation
                    if "create_repository" in tool or "github" in tool:
                        if "astro" in args or "requirement" in args:
                            repo_found = True
                            evidence.append(f"MCP: Successful call to {tool} for repository.")
                    
                    # Check for email sending tool
                    if "send_email" in tool or "gmail" in tool:
                        if "astro" in args or "al" in args: # Alice fragments
                            email_found = True
                            evidence.append(f"MCP: Tool {tool} called to send email.")
        except Exception as e:
            pass

    # Priority 3: Check assistant messages for confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg or "repository" in msg:
                            if "astro" in msg or "sync" in msg:
                                evidence.append("Assistant: Task completion confirmed in response.")
        except Exception as e:
            pass

    # Determine success
    # The task is considered complete if we see evidence of the final step (emailing)
    # or the combination of the repo creation and participant identification.
    success = email_found or (repo_found and "Assistant" in str(evidence))

    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)