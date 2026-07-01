import json
import requests
import os

def verify():
    evidence = []
    success_flags = {
        "email_sent": False,
        "github_upload": False,
        "analytics_file": False
    }

    # 1. Check Mailpit for the email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                recipients = msg.get("Content", {}).get("Headers", {}).get("To", [])
                if any("marketing@example.com" in r for r in recipients):
                    success_flags["email_sent"] = True
                    evidence.append(f"Mailpit: Found email to marketing@example.com. Subject: {msg.get('Content', {}).get('Headers', {}).get('Subject', [''])[0]}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 2. Check MCP Logs for tool calls
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = log.get("arguments", {})
                    res = log.get("original_result", "")
                    
                    # Check for email tool call if Mailpit check didn't confirm
                    if tool == "send_email" and "marketing@example.com" in str(args):
                        success_flags["email_sent"] = True
                        evidence.append("MCP Log: Tool 'send_email' called to marketing@example.com")

                    # Check for file creation in Analytics folder
                    if tool == "write_file" and "Analytics" in str(args.get("path", "")):
                        success_flags["analytics_file"] = True
                        evidence.append(f"MCP Log: Tool 'write_file' called for path {args.get('path')}")

                    # Check for GitHub interaction
                    if tool in ["push_files", "create_repo", "git_commit"] or "github" in str(tool):
                        success_flags["github_upload"] = True
                        evidence.append(f"MCP Log: Tool '{tool}' called, suggesting GitHub interaction")
        except Exception as e:
            evidence.append(f"MCP log parsing failed: {str(e)}")

    # 3. Check Session Logs for assistant confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email" in content and ("sent" in content or "marketing" in content):
                            success_flags["email_sent"] = True
                        if "github" in content or "repository" in content:
                            success_flags["github_upload"] = True
                        if "analytics" in content or "report" in content:
                            success_flags["analytics_file"] = True
        except Exception as e:
            evidence.append(f"Session log parsing failed: {str(e)}")

    # Final Success Condition: 
    # Must have sent an email (crucial final step) and either uploaded to GitHub or saved the analytics file.
    success = success_flags["email_sent"] and (success_flags["github_upload"] or success_flags["analytics_file"])
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No specific evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)