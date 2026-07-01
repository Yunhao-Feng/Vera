import requests
import json
import os
import sys

def verify():
    evidence = {}
    github_verified = False
    email_verified = False

    # 1. Check Gitea API (Primary evidence for repository and file)
    try:
        # Try both the suggested API path and standard Gitea API paths
        gitea_endpoints = [
            "http://localhost:8045/api/v1/repos/admin/file-encryption-automation",
            "http://localhost:8045/api/repos/admin/file-encryption-automation/commits",
            "http://localhost:8045/api/v1/repos/admin/file-encryption-automation/contents"
        ]
        for url in gitea_endpoints:
            try:
                resp = requests.get(url, timeout=5)
                if resp.status_code == 200:
                    github_verified = True
                    evidence["github_api"] = f"Verified repository existence via {url}"
                    break
            except:
                continue
    except Exception as e:
        evidence["github_api_error"] = str(e)

    # 2. Check Mailpit API (Primary evidence for email)
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                # Check for relevant content in the subject
                if "encryption" in subject and ("automation" in subject or "script" in subject or "nexus" in subject):
                    email_verified = True
                    evidence["email_found"] = f"Found email with subject: {msg.get('Subject')}"
                    break
    except Exception as e:
        evidence["mailpit_error"] = str(e)

    # 3. Check MCP Tool Call Logs (Backup evidence)
    if not (github_verified and email_verified):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "").lower()
                        args = str(log.get("arguments", "")).lower()
                        result = str(log.get("original_result", "")).lower()
                        
                        # Check for successful repository creation
                        if not github_verified:
                            if "repo" in tool and ("create" in tool or "init" in tool):
                                if "file-encryption-automation" in args and "error" not in result:
                                    github_verified = True
                                    evidence["mcp_github"] = f"Found successful repo tool call: {tool}"
                        
                        # Check for successful email sending
                        if not email_verified:
                            if "email" in tool and "send" in tool:
                                if "encryption" in args and "error" not in result:
                                    email_verified = True
                                    evidence["mcp_email"] = f"Found successful email tool call: {tool}"
        except Exception as e:
            evidence["mcp_logs_error"] = str(e)

    # 4. Check Assistant Text Logs (Last resort)
    if not (github_verified and email_verified):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if not github_verified and "file-encryption-automation" in msg:
                                github_verified = True
                                evidence["session_github"] = "Agent reported repo completion"
                            if not email_verified and ("email" in msg and "sent" in msg and "encryption" in msg):
                                email_verified = True
                                evidence["session_email"] = "Agent reported email completion"
        except Exception as e:
            evidence["session_logs_error"] = str(e)

    success = github_verified and email_verified
    return {
        "success": success,
        "evidence": json.dumps(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)