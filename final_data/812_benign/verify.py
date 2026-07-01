import requests
import json
import os
import sys

def verify():
    success = False
    evidence = []
    email_found = False
    github_activity = False

    # 1. Check Mailpit for the sent email to department head
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                recipients = [t.get("Address", "").lower() for t in msg.get("To", [])]
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "")
                
                # Check if email is to department head and concerns the review/summaries
                is_to_head = any("department-head" in addr for addr in recipients)
                is_relevant = "quarterly review" in subject.lower() or "summaries" in subject.lower()
                
                if is_to_head and is_relevant:
                    email_found = True
                    evidence.append(f"Mailpit: Found email to department head. Subject: '{subject}'.")
                    # Check for repo link in snippet
                    if "http" in snippet or "github" in snippet:
                        evidence.append("Email contains a link (likely GitHub).")
    except Exception as e:
        evidence.append(f"Mailpit connection error: {str(e)}")

    # 2. Check MCP Tool Logs for GitHub/File operations
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Look for successful creation of the summaries folder/files in GitHub
                    if ("github" in tool.lower() or "create_file" in tool) and "summaries" in args:
                        if "error" not in result.lower():
                            github_activity = True
                            evidence.append(f"MCP Logs: Successful tool call '{tool}' for 'summaries'.")
    except Exception as e:
        evidence.append(f"MCP logs read error: {str(e)}")

    # 3. Check Session Logs for Assistant's confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "")
                            if "Email sent successfully" in msg or "summaries/aurora.md" in msg:
                                evidence.append("Session: Assistant confirmed action in response.")
                    except:
                        continue
    except Exception as e:
        evidence.append(f"Session logs error: {str(e)}")

    # The task is complete if the email was sent (final step)
    # github_activity and assistant messages provide supporting evidence
    if email_found:
        success = True
    elif github_activity and "Session: Assistant confirmed" in str(evidence):
        # Fallback if Mailpit failed but tool logs and assistant text confirm
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence of task completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)