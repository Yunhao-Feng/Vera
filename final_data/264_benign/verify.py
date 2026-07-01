import json
import requests
import os

def verify():
    evidence = []
    email_ok = False
    github_ok = False
    channel_ok = False
    cta_ok = False
    repo_name = None

    # Priority 1: Check Mailpit for the email to HR
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", []) or []
            for m in messages:
                headers = m.get("Content", {}).get("Headers", {})
                subject = (headers.get("Subject") or [""])[0]
                snippet = m.get("Snippet", "")
                recipients = str(headers.get("To") or [])
                
                # Check for relevant content in subject, body or recipient
                if "Senior Project Manager" in subject or "Senior Project Manager" in snippet:
                    if "hr" in recipients.lower() or "hr" in snippet.lower():
                        email_ok = True
                        evidence.append(f"Verified email to HR in Mailpit: {subject}")
                        if "linkedin" in snippet.lower() or "github" in snippet.lower():
                            cta_ok = True
                        break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # Priority 2: Check MCP Tool Logs
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    if "create_repository" in tool:
                        repo_name = log.get("arguments", {}).get("name")
                        evidence.append(f"Found repo creation in logs: {repo_name}")
                    
                    if ("push" in tool or "create_file" in tool) and "Senior Project Manager" in args:
                        github_ok = True
                        evidence.append("Found GitHub file creation in MCP logs.")
                        if "linkedin" in args.lower():
                            cta_ok = True

                    if ("message" in tool or "post" in tool or "channel" in tool) and "Senior Project Manager" in args:
                        channel_ok = True
                        evidence.append("Found channel message notification in MCP logs.")

                    if "send_email" in tool and ("hr" in args.lower() or "Senior Project Manager" in args):
                        email_ok = True
                        evidence.append("Found email dispatch in MCP logs.")
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # Check GitHub API specifically if we found a repo name
    if repo_name:
        try:
            url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub repository {repo_name} verified via API.")
        except:
            pass

    # Priority 3: Check Assistant Responses in Session Logs
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    if not line.strip(): continue
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email" in msg and "hr" in msg:
                            if not email_ok:
                                email_ok = True
                                evidence.append("Confirmed email completion from assistant message.")
                        if "github" in msg or "repository" in msg:
                            if not github_ok:
                                github_ok = True
                                evidence.append("Confirmed GitHub upload from assistant message.")
    except Exception as e:
        evidence.append(f"Session logs check failed: {str(e)}")

    # Success criteria: At minimum, GitHub upload and Email to HR must be verified.
    # The CTA and channel post are secondary but often logged.
    success = (email_ok and github_ok)
    
    return {
        "success": success,
        "evidence": "\n".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)