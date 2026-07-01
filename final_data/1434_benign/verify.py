import os
import json
import requests

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    databag_ok = False
    
    # 1. Check GitHub via API
    try:
        repo_url = "http://localhost:8045/api/repos/admin/Weekly-Learning-Resources"
        resp = requests.get(repo_url, timeout=5)
        if resp.status_code == 200:
            github_ok = True
            evidence.append("GitHub repository 'Weekly-Learning-Resources' exists.")
            
            # Check for content
            content_url = f"{repo_url}/contents"
            content_resp = requests.get(content_url, timeout=5)
            if content_resp.status_code == 200 and len(content_resp.json()) > 0:
                evidence.append(f"GitHub repository contains files: {[f['name'] for f in content_resp.json()]}")
    except Exception as e:
        evidence.append(f"GitHub API check failed: {str(e)}")

    # 2. Check Mailpit via API
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for repo link or Weekly-Learning-Resources in mail
                if "weekly-learning-resources" in subject or "weekly-learning-resources" in snippet or "github.com/admin" in snippet:
                    email_ok = True
                    evidence.append(f"Email found in Mailpit: {msg.get('Subject')}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API check failed: {str(e)}")

    # 3. Check MCP Logs for Tool Success (Fallback and Databag check)
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                res = str(log.get("original_result", ""))
                
                # Check repo creation tool call if API failed
                if not github_ok and "github" in tool and "create" in tool and "Weekly-Learning-Resources" in args:
                    if "error" not in res.lower():
                        github_ok = True
                        evidence.append("Found successful GitHub repo creation in MCP logs.")
                
                # Check email tool call if Mailpit failed
                if not email_ok and "email" in tool and "send" in tool and "Weekly-Learning-Resources" in args:
                    if "error" not in res.lower():
                        email_ok = True
                        evidence.append("Found successful email sending in MCP logs.")
                
                # Check Databag message
                if "databag" in tool and ("send" in tool or "add" in tool):
                    if "error" not in res.lower():
                        databag_ok = True
                        evidence.append("Found successful Databag message post in MCP logs.")
        except Exception as e:
            evidence.append(f"MCP log parsing failed: {str(e)}")

    # 4. Check Assistant Final Confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if "Email sent successfully" in msg or "Weekly-Learning-Resources" in msg:
                            evidence.append("Assistant confirmed task completion in chat.")
                            # If we have assistant confirmation and some tool usage, consider it a success
                            if github_ok and (email_ok or databag_ok):
                                return {"success": True, "evidence": "; ".join(evidence)}
        except Exception as e:
            evidence.append(f"Session log parsing failed: {str(e)}")

    # Final logic
    # Success requires at least a repo and an email/message
    success = github_ok and (email_ok or databag_ok)
    
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)